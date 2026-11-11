"""Physics Studio: edit a scene config over the same picture a film renders (SPEC D15).

Panels ported in trimmed form from Defect-Studio: outliner, object properties, bond settings,
element catalog, viewport mouse, undo. Every change goes through :mod:`.document`; this module
only draws widgets and turns clicks into those edits.
"""

from __future__ import annotations

import itertools
from collections import Counter
from dataclasses import replace
from pathlib import Path

import numpy as np
import pyglet
import yaml

pyglet.options["shadow_window"] = False  # manimgl's hidden pyglet window would steal focus

from ase.data import chemical_symbols
from imgui_bundle import hello_imgui, imgui
from imgui_bundle import portable_file_dialogs as pfd

from physics_manim.core.axes import crystal_axes, reciprocal_axes
from physics_manim.core.elements import CATEGORY_COLORS, category, table_position
from physics_manim.core.structure import Site, pair_key
from physics_manim.core.style import package_layer
from physics_manim.core.volumes import KINDS
from physics_manim.studio import document as edits
from physics_manim.studio import theme
from physics_manim.studio.document import Document
from physics_manim.studio.gizmo import GizmoMixin
from physics_manim.studio.measure import MeasureMixin
from physics_manim.studio.orbital_panel import OrbitalPanelMixin
from physics_manim.studio.overlays import OverlaysMixin, _u32
from physics_manim.studio.preferences import Preferences, PreferencesMixin
from physics_manim.studio.toolbars import ToolbarMixin
from physics_manim.studio.viewport import SharedCamera, Viewport, film_camera, turn

FILM_SIZE = (1920, 1080)  # pixels of a PNG export (F12): the film's frame
CONFIG_FILTER = ["Scene config", "*.yaml *.yml"]

ARROWS = {  # arrow key -> (right, up) step of the camera (Defect-Studio's orbit keys)
    imgui.Key.left_arrow: (-1, 0),
    imgui.Key.right_arrow: (1, 0),
    imgui.Key.up_arrow: (0, 1),
    imgui.Key.down_arrow: (0, -1),
}


def _only(io, ctrl: bool = False, shift: bool = False, alt: bool = False) -> bool:
    """The modifiers held are exactly these."""
    return (io.key_ctrl, io.key_shift, io.key_alt) == (ctrl, shift, alt)


def _edited(old, new, digits: int = 4) -> tuple:
    """A three-field drag's result: the fields the user moved, rounded; the others exactly
    as they were (ImGui hands back float32 copies of all three)."""
    return tuple(
        round(float(b), digits) if abs(float(b) - a) > 1e-5 * max(1.0, abs(a)) else a
        for a, b in zip(old, new)
    )


class Studio(
    PreferencesMixin, GizmoMixin, ToolbarMixin, OrbitalPanelMixin, OverlaysMixin, MeasureMixin
):
    def __init__(self, path: str | None = None):
        self.document: Document | None = None
        self.selection: set[int] = set()
        self.element = "N"  # chosen in the element catalog, used by "Substitute"
        self.message = ""  # the last error
        self.show_settings = False
        try:
            self.preferences = Preferences.load()
        except (ValueError, TypeError, OSError, yaml.YAMLError) as error:
            self.preferences = Preferences()
            self.message = f"Cannot load Studio preferences: {error}"
        self.note = ""  # the last success, e.g. where the config was saved
        self.view: Viewport | None = None
        self.shown = None  # the config the view was built from
        self.cache = None  # (config, structure, style sheet)
        self.form = None  # the Source panel's fields, until "Read again"
        self.start = path
        self.dragging = None  # the control whose drag the document's preview belongs to
        self.pending = None  # an action waiting for an answer about unsaved changes
        self.failed = None  # (config, start view) the view could not draw: not retried
        self.homed = None  # the document the camera was last fitted to
        self.volume = None  # the selected hide volume, edited in the Volumes panel
        self.show_start = False  # draw the hide volumes where their animations start
        self.bond_selection: set = set()  # bond keys
        self.tool = "select"  # left button in the view: select, box or circle
        self.selection_mode = 3  # DS: All; index in toolbars.SELECTION_MODES
        self.tool_callbacks = {}  # tool name -> zero-argument action, registered by tool owners
        self.brush = 48.0  # circle tool radius, pixels (Defect-Studio's default)
        self.box_start = None  # where a box drag started (window point)
        self.hover = None  # what the mouse is over in the view, as :meth:`hit_at` gives
        self.hover_key = None  # mouse, view and picture the hover was found for
        self.show_lengths = False  # bond lengths over every drawn bond
        self.show_film_frame = True
        self.nav_drag = False  # orbiting by the navigation gizmo's disc
        self.view_box = (0.0, 0.0, 1.0, 1.0)  # the picture in window coordinates
        self.category_colors = True  # table fills only; atoms keep their style colours
        self.axes = None  # the selected local axes (name), edited in Properties
        self.hidden_axes: set[str] = set()  # local axes not drawn in the view (H)
        self.show_axes = True  # local axes overlay
        self.show_cell = False  # cell edges overlay
        self.axes_length = 1.6  # Å, drawn length of local axes (Defect-Studio's default)
        self.axes_width = 2.5  # pixels
        self.rotation_step = 1.0  # degrees per arrow key (Defect-Studio's default)
        self.pan_step = 10.0  # pixels per Shift + arrow key
        self.order: list[int] = []  # selected sites in the order they were clicked
        self.hits: list[tuple[int, tuple[int, int, int]]] = []  # ordered site images
        self.cancelled_right_click = False
        self.view_focused = False  # the view panel had focus or the mouse last frame
        self.want_add = False  # Shift+A: open the Add menu
        self.want_context = False
        self.cursor_3d = (0.0, 0.0, 0.0)  # world Å, editor state only
        self.euler_draft = None  # local axes' angles while their field is dragged
        self.toolbar_box = (0.0, 0.0, 0.0, 0.0)  # the view's toolbar, window points
        self.vertical_toolbar_box = (0.0, 0.0, 0.0, 0.0)
        self.idling = None  # the runner's idling setting while a transition runs
        self.orbital_selection: list[str] = []  # orbital IDs, in the order clicked
        self.orbital_anchor = True  # Add > Orbital: on the selected atoms (DS checkbox)
        self.orbital_z = 0.0  # Z for shells outside the Clementi-Raimondi table; 0 = none
        self.want_orbital_menu = False  # the vertical toolbar's "add orbital" button
        self.tool_callbacks["add_orbital"] = lambda: setattr(self, "want_orbital_menu", True)
        self.label_selection: set[str] = set()  # measurement pins (DS labels)
        self.measure_points: list = []  # atoms clicked so far with a measuring tool
        self.label_boxes: dict = {}  # pin -> (x, y, reach) of its label on the window
        self.tool_callbacks["measure_distance"] = lambda: self.start_measuring("distance")
        self.tool_callbacks["measure_angle"] = lambda: self.start_measuring("angle")
        self.init_gizmo()

    # --- state -------------------------------------------------------------------------------

    def model(self):
        """Structure and style sheet of the shown config (computed once per config)."""
        config = self.document.config
        if self.cache is None or self.cache[0] is not config:
            self.cache = (config, config.structure(), config.style_sheet())
        return self.cache[1], self.cache[2]

    def act(self, edit, *args, preview: str | None = None, **fields) -> None:
        """Apply ``edit(config, *args, **fields)`` as one undo step. With ``preview`` (the name
        of the control being dragged) the edit is only shown until that control lets go; a drag
        of another control, or any other edit, first makes the earlier drag its own step.
        Errors go to the status bar and change nothing."""
        document = self.document
        if self.modal is not None:
            self.finish_transform(False)
        try:
            if preview is None or preview != self.dragging:
                document.commit()
            config = edit(document.config, *args, **fields)
            if preview is None:
                document.apply(config)
            else:
                document.show(config)
            self.dragging = preview
            self.message = ""
        except (ValueError, KeyError, OSError) as error:
            self.message = str(error)

    def guarded(self, action) -> None:
        """Run ``action`` now, or after asking what to do with unsaved changes."""
        if self.document is not None and self.document.dirty:
            self.pending = action
        else:
            action()

    def confirm_exit(self) -> bool:
        """hello_imgui asks before closing the window (no ImGui calls allowed here)."""
        if self.document is None or not self.document.dirty:
            return True
        self.pending = self.quit
        return False

    @staticmethod
    def quit() -> None:
        hello_imgui.get_runner_params().app_shall_exit = True

    def ask_about_changes(self) -> None:
        """The modal for :meth:`guarded`: save, discard or cancel."""
        title = "Unsaved changes"
        if self.pending is not None and not imgui.is_popup_open(title):
            imgui.open_popup(title)
        if not imgui.begin_popup_modal(title, None, imgui.WindowFlags_.always_auto_resize)[0]:
            return
        imgui.text("The scene config has changes that are not saved.")
        go = None
        if imgui.button("Save"):
            self.save()
            if not self.document.dirty:  # a cancelled file dialog keeps the question open
                go = True
        imgui.same_line()
        if imgui.button("Discard"):
            go = True
        imgui.same_line()
        if imgui.button("Cancel") or imgui.is_key_pressed(imgui.Key.escape):
            go = False
        if go is not None:
            action, self.pending = self.pending, None
            imgui.close_current_popup()
            if go:
                action()
        imgui.end_popup()

    def open(self, path: str) -> None:
        try:
            if Path(path).suffix.lower() in (".yaml", ".yml"):
                document = Document.load(path)
            else:
                document = Document.open(path)
        except Exception as error:  # noqa: BLE001 - any reader error is shown, not raised
            self.message = f"{Path(path).name}: {error}"
            return
        self.document, self.selection, self.shown, self.message = document, set(), None, ""
        self.form = None
        self.bond_selection, self.volume, self.hover, self.hover_key = set(), None, None, None
        self.dragging = self.box_start = self.modal = None
        self.last_transform = None
        self.nav_drag = False
        self.axes, self.hidden_axes, self.order = None, set(), []
        self.orbital_selection = []
        self.hits = []

    def save(self, ask: bool = False) -> None:
        if self.document is None:
            return
        path = self.document.path
        if ask or path is None:
            default = str(Path(self.document.config.source.path).with_suffix(".yaml"))
            path = pfd.save_file("Save scene config", default, CONFIG_FILTER).result()
            if not path:
                return
        try:
            self.document.save(path)
            self.message, self.note = "", f"saved {path}"
        except (ValueError, OSError) as error:
            self.message = str(error)

    # --- frame -------------------------------------------------------------------------------

    def post_init(self) -> None:
        hello_imgui.add_assets_search_path(str(theme.ASSETS))
        self.view = Viewport(SharedCamera(**film_camera()))
        self.apply_preferences()
        if self.start:
            self.open(self.start)

    def frame(self) -> None:
        """Runs every frame before the panels: shortcuts and ending continuous edits."""
        self.settings_window()
        if self.view is not None:
            self.view.outline_width = (
                self.preferences.outline_width * imgui.get_style().font_scale_dpi
            )
        self.ask_about_changes()
        document = self.document
        if document is None:
            return
        self.prune_selection()
        if (
            self.modal is None
            and document.preview is not None
            and not (imgui.is_any_mouse_down() or imgui.is_any_item_active())
        ):
            document.commit()
            self.dragging = None
            if self.view is not None and self.view.orbital_preview:
                self.view.orbital_preview.clear()
                self.shown = None
        io = imgui.get_io()
        if io.want_text_input or self.pending is not None:
            return
        if self.modal is not None:
            return
        key, K = imgui.is_key_pressed, imgui.Key
        if io.key_ctrl and not io.key_alt and key(K.z):
            document.commit()
            document.redo() if io.key_shift else document.undo()
        elif _only(io, ctrl=True) and key(K.y):
            document.commit()
            document.redo()
        elif _only(io, ctrl=True) and key(K.s):
            self.save()
        elif _only(io) and key(K.f12, False):
            self.export_png()

    def keys_free(self) -> bool:
        """No text being typed, no question pending, no widget in use, no popup open."""
        return not imgui.get_io().want_text_input and self.pending is None and self.view_free()

    def scene_keys(self, in_view: bool) -> None:
        """Defect-Studio's selection and tool keys, with exactly these modifiers; called by
        the view (and its navigation keys) or the outliner while it has the focus:
        Ctrl+A all, H hide, Alt+H show all, Delete, I invert, Shift+A add, T/B/C tools, Esc."""
        io, K = imgui.get_io(), imgui.Key

        def key(name) -> bool:
            return imgui.is_key_pressed(name, False)

        numbers = (K._1, K._2, K._3, K._4, K._5)
        if self.transform_keys(io, key):
            return
        if self.measure_keys(io, key):
            return
        if _only(io, ctrl=True) and any(key(number) for number in numbers):
            self.selection_mode = next(i for i, number in enumerate(numbers) if key(number))
            self.hover_key = None
        elif _only(io, ctrl=True) and key(K.a):
            self.selection = self.drawn_sites()
        elif _only(io, alt=True) and key(K.h):
            self.act(edits.set_visible, [s.id for s in self.model()[0].sites], True)
            self.hidden_axes = set()
        elif _only(io) and key(K.h):
            self.hide_selected()
        elif _only(io) and key(K.delete):
            self.delete_selected()
        elif _only(io) and key(K.i):
            self.selection = self.drawn_sites() - self.selection
        elif _only(io, shift=True) and key(K.a):
            self.want_add = True
        elif _only(io) and (key(K.t) or key(K.b) or key(K.c)):
            self.tool = "select" if key(K.t) else "box" if key(K.b) else "circle"
            self.box_start = None
        elif _only(io) and key(K.escape):
            if self.tool != "select":
                self.tool, self.box_start = "select", None
            else:
                self.selection, self.bond_selection, self.volume = set(), set(), None
                self.axes = None
        elif in_view and self.view is not None:
            self.view_keys(io)

    def view_free(self) -> bool:
        """The view's keys work while no widget is in use and no popup is open (Defect-Studio
        binds them to the focused viewport)."""
        return not imgui.is_any_item_active() and not imgui.is_popup_open(
            "", imgui.PopupFlags_.any_popup_id
        )

    def drawn_sites(self) -> set[int]:
        """Sites the view draws (not hidden, not cut by a volume); all without a view."""
        structure = self.view.structure if self.view is not None else None
        if structure is None:
            return {s.id for s in self.model()[0].sites}
        return {i for i, m in structure.atoms.items() if m.has_points() or m.submobjects}

    def view_keys(self, io) -> None:
        """Defect-Studio's view keys: 1/2/3 look along a/b/c (along local x/y/z when there are
        local axes; Shift: a/b/c always), Alt + 1/2/3 along a*/b*/c*; arrows orbit by the step
        (Alt: while held), Home/End/PageUp/PageDown by 90°; Q/E roll (Alt: while held);
        Shift + arrows pan; = and - zoom; the full stop centres on the selection."""
        view, K = self.view, imgui.Key

        def key(name) -> bool:
            return imgui.is_key_pressed(name, False)

        plain, shift, alt = _only(io), _only(io, shift=True), _only(io, alt=True)
        for n, number in enumerate((K._1, K._2, K._3)):
            if key(number) and (plain or shift or alt):
                local = plain and self.local_axes() is not None
                self.look_along("xyz"[n] if local else "abc"[n] + ("*" if alt else ""))
                return
        step = self.rotation_step
        for arrow, (right, up) in ARROWS.items():
            if alt and imgui.is_key_down(arrow):
                view.settle()
                turn(view.frame, right * step, up * step)
            elif shift and key(arrow):
                _, _, width, height = self.view_box
                view.pan_by(-right * self.pan_step / width, up * self.pan_step / height)
            elif plain and key(arrow):
                view.orbit_by(right * step, up * step)
        for name, sign in ((K.q, 1), (K.e, -1)):
            if alt and imgui.is_key_down(name):
                view.settle()
                turn(view.frame, roll_degrees=sign * step)
            elif plain and key(name):
                view.roll_by(sign * step)
        if not plain:
            return
        quarter = {K.home: (-90, 0), K.end: (90, 0), K.page_up: (0, 90), K.page_down: (0, -90)}
        for name, (right, up) in quarter.items():
            if key(name):
                view.orbit_by(right, up)
        if key(K.equal) or key(K.keypad_add):
            view.zoom_by(1)
        elif key(K.minus) or key(K.keypad_subtract):
            view.zoom_by(-1)
        elif key(K.period) and self.selection and view.structure is not None:
            drawn = [i for i in self.selection if i in view.structure.atoms]
            if drawn:
                view.frame_points([view.structure.site_point(i) for i in drawn])

    def local_axes(self):
        """The local axes 1/2/3 look along: the selected ones, else the first."""
        axes = self.document.config.axes
        chosen = [a for a in axes if a.name == self.axes]
        return (chosen or list(axes) or [None])[0]

    def look_along(self, which: str) -> None:
        """Look along a, b, c, a*, b*, c* or the local x, y, z (camera on the + side, z up;
        for local axes their z up, or their y when looking along z, as Defect-Studio does)."""
        up = (0.0, 0.0, 1.0)
        if which in ("x", "y", "z"):
            axes = self.local_axes()
            if axes is None:
                return
            direction = getattr(axes, which)
            up = axes.y if which == "z" else axes.z
        else:
            direction = self.crystal_direction(which)
            if direction is None:
                self.message = f"the structure has no {which} axis"
                return
        self.view.look_toward(direction, up)

    def crystal_direction(self, which: str):
        """a, b, c or a*, b*, c* of the shown structure; None where the cell has none."""
        model = self.model()[0]
        rows = (reciprocal_axes if which.endswith("*") else crystal_axes)(model)
        row = None if rows is None else rows["abc".index(which[0])]
        return None if row is None or np.linalg.norm(row) < 1e-9 else row

    def hide_selected(self) -> None:
        """H: hide the selected sites and bonds (config), and the selected local axes (view)."""
        sites, bonds = sorted(self.selection), sorted(self.bond_selection)
        if sites or bonds:
            self.act(lambda c: edits.hide_bonds(edits.set_visible(c, sites, False), bonds))
            self.bond_selection = set()
        if self.axes is not None:
            self.hidden_axes.add(self.axes)

    def delete_selected(self) -> None:
        """Delete: sites become vacancies, bonds hidden, orbitals, a volume or local axes
        removed."""
        if self.label_selection and not self.selection and not self.bond_selection:
            self.act(edits.remove_measurements, sorted(self.label_selection))
            self.label_selection = set()
        elif self.orbital_selection and not self.selection and not self.bond_selection:
            self.delete_orbitals(self.orbital_selection)
        elif self.selection:
            self.act(edits.make_vacancies, sorted(self.selection))
        elif self.bond_selection:
            self.act(edits.hide_bonds, sorted(self.bond_selection))
            self.bond_selection = set()
        elif self.volume is not None:
            self.act(edits.remove_volume, self.volume)
            self.volume = None
        elif self.axes is not None:
            self.act(edits.remove_axes, self.axes)
            self.axes = None

    def export_png(self) -> None:
        """F12 (Defect-Studio): the view in the film's frame, saved next to the config."""
        if self.view is None or self.view.structure is None:
            return
        self.view.settle()
        document = self.document
        base = document.path or Path(document.config.source.path)
        folder, stem = base.parent, base.stem
        path = next(
            folder / f"{stem}-view-{n}.png"
            for n in itertools.count(1)
            if not (folder / f"{stem}-view-{n}.png").exists()
        )
        try:
            from PIL import Image

            Image.fromarray(self.view.image(FILM_SIZE)).save(path)
            self.message, self.note = "", f"saved {path}"
        except OSError as error:
            self.message = str(error)

    def prune_selection(self) -> None:
        """After undo, redo or an edit, drop selected sites, bonds and a volume the config no
        longer has (a later Delete must not hit something of the same name)."""
        config = self.document.config
        if getattr(self, "pruned", None) is config:
            return
        self.pruned = config
        self.selection &= {s.id for s in config.structure().sites}
        if self.bond_selection:
            found = config.structure().bonds(config.bonds)
            found += config.structure().vacancy_bonds(config.bonds)
            self.bond_selection &= {b.key for b in found}
        if self.volume not in {v.name for v in config.hide_volumes}:
            self.volume = None
        names = {a.name for a in config.axes}
        if self.axes not in names:
            self.axes = None
        self.hidden_axes &= names
        orbitals = {o.id for o in config.orbitals}
        self.orbital_selection = [i for i in self.orbital_selection if i in orbitals]

    def menus(self) -> None:
        if imgui.begin_menu("Tools"):
            if imgui.menu_item_simple("Preferences"):
                self.show_settings = True
            imgui.end_menu()
        if imgui.begin_menu("File"):
            if imgui.menu_item_simple("Open structure..."):
                chosen = pfd.open_file("Open a structure file (read by ASE)").result()
                if chosen:
                    self.guarded(lambda: self.open(chosen[0]))
            if imgui.menu_item_simple("Open scene config..."):
                chosen = pfd.open_file("Open a scene config", "", CONFIG_FILTER).result()
                if chosen:
                    self.guarded(lambda: self.open(chosen[0]))
            loaded = self.document is not None
            if imgui.menu_item_simple("Save", "Ctrl+S", enabled=loaded):
                self.save()
            if imgui.menu_item_simple("Save as...", enabled=loaded):
                self.save(ask=True)
            imgui.end_menu()
        if imgui.begin_menu("Edit"):
            document = self.document
            imgui.begin_disabled(self.modal is not None)
            if imgui.menu_item_simple(
                "Undo", "Ctrl+Z", enabled=document is not None and document.index > 0
            ):
                document.undo()
            if imgui.menu_item_simple(
                "Redo",
                "Ctrl+Y",
                enabled=document is not None and document.index + 1 < len(document.history),
            ):
                document.redo()
            imgui.end_disabled()
            imgui.end_menu()
        if imgui.begin_menu("Camera"):
            if imgui.menu_item_simple("Reset view", enabled=self.view is not None):
                self.view.home()
            if imgui.menu_item_simple("Export PNG", "F12", enabled=self.view is not None):
                self.export_png()
            imgui.end_menu()

    def status(self) -> None:
        document = self.document
        if document is None:
            imgui.text("File > Open structure... (POSCAR, CIF, XYZ, ...) or a scene config")
        else:
            name = document.path.name if document.path else "unsaved"
            source = document.config.source.path.name
            imgui.text(f"{name}{' *' if document.dirty else ''}  |  {source}")
        if self.message:
            imgui.same_line()
            imgui.text_colored(imgui.ImVec4(1, 0.5, 0.4, 1), f"  {self.message}")
        elif self.note:
            imgui.same_line()
            imgui.text_disabled(f"  {self.note}")

    # --- panels --------------------------------------------------------------------------------

    def viewport(self) -> None:
        if self.document is None or self.view is None:
            imgui.text_disabled("No structure open.")
            return
        view, config = self.view, self.document.config
        wanted = (config, self.show_start)
        if self.shown is not config and self.failed != wanted:
            try:
                view.show(config, start=self.show_start)
                self.shown = config
            except Exception as error:  # noqa: BLE001 - e.g. a label LaTeX cannot compile
                self.failed = wanted
                self.message = f"cannot draw this config: {error}"
        if view.structure is None:
            imgui.text_disabled("Nothing drawn yet.")
            return

        # the picture fills the panel: the camera draws at the panel's size in pixels
        avail = imgui.get_content_region_avail()
        width, height = max(1.0, avail.x), max(1.0, avail.y)
        corner = imgui.get_cursor_screen_pos()
        pixels = imgui.get_io().display_framebuffer_scale
        if hasattr(view.camera, "resize"):
            view.camera.resize(round(width * pixels.x), round(height * pixels.y))
        if self.homed is not self.document:
            view.home()
            self.homed = self.document
        stale = self.shown is not config  # the picture is of an earlier state
        view.set_selection(self.selection, self.bond_selection, self.orbital_selection)
        texture = view.render()
        self.view_box = (corner.x, corner.y, width, height)
        imgui.invisible_button(
            "view",
            imgui.ImVec2(width, height),
            imgui.ButtonFlags_.mouse_button_left | imgui.ButtonFlags_.mouse_button_middle,
        )
        hovered, active = imgui.is_item_hovered(), imgui.is_item_active()
        self.view_focused = hovered or imgui.is_window_focused(
            imgui.FocusedFlags_.root_and_child_windows
        )
        released = imgui.is_mouse_released(1)
        if (
            self.modal is None
            and not self.cancelled_right_click
            and hovered
            and released
            and not imgui.internal.is_mouse_drag_past_threshold(1)
        ):
            self.want_context = True
        if released:
            self.cancelled_right_click = False
        io = imgui.get_io()
        if self.view_focused and self.keys_free():
            self.scene_keys(in_view=True)
        held = io.key_alt and self.view_focused
        held = held and any(map(imgui.is_key_down, (*ARROWS, imgui.Key.q, imgui.Key.e)))
        self.keep_awake(view.moving or held)
        draw = imgui.get_window_draw_list()
        end = imgui.ImVec2(corner.x + width, corner.y + height)
        tint = _u32(imgui.ImVec4(0.45, 0.45, 0.45, 1) if stale else imgui.ImVec4(1, 1, 1, 1))
        draw.add_image(
            imgui.ImTextureRef(texture), corner, end, imgui.ImVec2(0, 1), imgui.ImVec2(1, 0), tint
        )
        draw.push_clip_rect(corner, end, True)  # overlays stay on the picture
        try:
            if self.show_film_frame:
                self.film_frame(draw)
            if stale:  # no picking against a picture that is not the document
                draw.add_text(corner, _u32(imgui.ImVec4(1, 0.5, 0.4, 1)), "  not the current state")
                return
            owned = self.transform_gizmo(draw, hovered)
            owned = self.navigation_gizmo(draw, hovered and not owned) or owned
            self.view_input(hovered and not owned, active and not owned)
            self.overlays(draw, hovered and not owned)
        finally:
            draw.pop_clip_rect()
        self.toolbar(corner)
        self.add_menu()
        self.orbital_add_popup()

    def keep_awake(self, moving: bool) -> None:
        """A camera transition must not wait for input: no idling while it runs, the runner's
        own setting back after."""
        idling = hello_imgui.get_runner_params().fps_idling
        if moving and self.idling is None:
            self.idling, idling.enable_idling = idling.enable_idling, False
        elif not moving and self.idling is not None:
            idling.enable_idling, self.idling = self.idling, None

    def to_view(self, p) -> tuple[float, float]:
        """Window point to picture coordinates ([-1, 1] across, y up)."""
        x0, y0, width, height = self.view_box
        return 2 * (p.x - x0) / width - 1, 1 - 2 * (p.y - y0) / height

    def view_input(self, hovered: bool, active: bool) -> None:
        """Mouse in the view (Defect-Studio): middle drag orbits, Shift + middle pans, wheel
        zooms, Alt + left orbits (touchpads); left button by tool: click selects, box drag
        selects a rectangle, the circle brush paints a selection (wheel: brush size)."""
        view, io = self.view, imgui.get_io()
        mouse = io.mouse_pos
        _, _, width, height = self.view_box
        if hovered and io.mouse_wheel:
            if self.tool == "circle":
                self.brush = float(np.clip(self.brush + 6.0 * io.mouse_wheel, 6.0, 400.0))
            else:
                view.zoom(io.mouse_wheel)
        drag = io.mouse_delta.x / width, io.mouse_delta.y / height
        middle = imgui.is_mouse_down(2)
        touch = io.key_alt and imgui.is_mouse_down(0)
        if active and (middle or touch) and drag != (0.0, 0.0):
            if io.key_shift:
                view.pan(*drag)
            else:
                view.orbit(*drag)
        if io.key_alt:
            return
        if self.tool.startswith("measure"):
            if hovered and imgui.is_mouse_clicked(0):
                self.measure_click(self.hit_at(mouse))
        elif self.tool in ("select", "move", "rotate", "scale"):
            if hovered and imgui.is_mouse_clicked(0):
                label = self.label_at(mouse) if self.can_select("label") else None
                if label is not None:
                    self.select_label(label)
                else:
                    self.select_hit(self.hit_at(mouse))
            key = (mouse.x, mouse.y, self.view_box, view.revision, hovered, self.selection_mode)
            if imgui.is_any_mouse_down():  # orbiting or dragging: no hover to show
                self.hover, self.hover_key = None, None
            elif key != self.hover_key:
                self.hover_key = key
                self.hover = self.hit_at(mouse) if hovered else None
        elif self.tool == "box":
            if hovered and imgui.is_mouse_clicked(0):
                self.box_start = (mouse.x, mouse.y)
            if self.box_start is not None and imgui.is_mouse_released(0):
                (ax, ay), (bx, by) = self.box_start, (mouse.x, mouse.y)
                self.box_start = None
                low, high = (
                    np.array([min(ax, bx), min(ay, by)]),
                    np.array([max(ax, bx), max(ay, by)]),
                )
                mode = "add" if io.key_shift else "subtract" if io.key_ctrl else "replace"
                self.select_region(lambda p: np.all((p >= low) & (p <= high), axis=1), mode)
        elif self.tool == "circle" and hovered and imgui.is_mouse_down(0):
            centre = np.array([mouse.x, mouse.y])
            self.select_region(
                lambda p: np.linalg.norm(p - centre, axis=1) <= self.brush,
                "subtract" if io.key_shift else "add",
            )

    def select_region(self, inside, mode: str) -> None:
        """Apply the click selection mask to every drawn kind, for box and circle alike."""
        structure = self.view.structure
        candidates = []
        for kind, parts in (
            (
                "site",
                [((i, (0, 0, 0)), m) for i, m in structure.atoms.items()]
                + list(structure.images.items()),
            ),
            (
                "bond",
                list(structure.bonds.items())
                + [(key, m) for (key, _), m in structure.image_bonds.items()],
            ),
            ("orbital", list(structure.orbitals.items())),
        ):
            if self.can_select(kind):
                candidates += [
                    (kind, key, getattr(m, "body", m).get_center())
                    for key, m in parts
                    if m.has_points() or m.submobjects
                ]
        found = []
        if candidates:
            points = self.to_screen(self.view.project_all([p for _, _, p in candidates]))
            found = [(kind, key) for (kind, key, _), ok in zip(candidates, inside(points)) if ok]
        if self.can_select("label"):
            labels = self.measurement_labels()
            if labels:
                found += [
                    ("label", row[0])
                    for row, ok in zip(labels, inside(np.array([row[2] for row in labels])))
                    if ok
                ]
        if self.document is not None:
            for kind, rows in (("axes", self.axes_lines()), ("volume", self.outlines())):
                if self.can_select(kind):
                    for key, points in rows:
                        points = (
                            np.vstack(points)
                            if kind == "volume" and len(points)
                            else np.asarray(points)
                        )
                        points = points.reshape(-1, 2)
                        if len(points) and np.any(inside(points)):
                            found.append((kind, key))
        if mode == "replace":
            self.selection, self.bond_selection, self.label_selection = set(), set(), set()
            self.orbital_selection, self.hits, self.order = [], [], []
            self.volume = self.axes = None
        for kind, key in found:
            if kind in ("axes", "volume"):
                if mode == "subtract":
                    if getattr(self, kind) == key:
                        setattr(self, kind, None)
                else:
                    setattr(self, kind, key)
                continue
            if kind == "site":
                site, shift = key
                chosen, key = self.selection, site
            else:
                chosen = {
                    "bond": self.bond_selection,
                    "orbital": self.orbital_selection,
                    "label": self.label_selection,
                }[kind]
            if mode == "subtract":
                if key in chosen:
                    chosen.remove(key)
            elif key not in chosen:
                if isinstance(chosen, set):
                    chosen.add(key)
                else:
                    chosen.append(key)
            if kind == "site" and mode != "subtract" and (site, shift) not in self.hits:
                self.hits.append((site, shift))
        self.hits = [(i, shift) for i, shift in self.hits if i in self.selection]
        self.order = [i for i in self.order if i in self.selection]

    def select_hit(self, hit) -> None:
        """Click on a site, bond or volume edge (or on nothing): Ctrl toggles, Shift adds,
        else select only it."""
        io = imgui.get_io()
        if hit is not None and not self.can_select(hit[0]):
            hit = None
        kind, key = hit[:2] if hit is not None else (None, None)
        shift = hit[2] if kind == "site" and len(hit) == 3 else (0, 0, 0)
        if not (io.key_ctrl or io.key_shift):
            self.selection, self.bond_selection = set(), set()
            self.hits = []
            self.orbital_selection = []
            self.label_selection = set()
            if kind != "volume":
                self.volume = None
            if kind != "axes":
                self.axes = None
        if kind == "volume":
            self.volume = key
        elif kind == "axes":
            self.axes = key
        elif kind == "orbital":
            on = key in self.orbital_selection
            if io.key_ctrl and on:
                self.orbital_selection.remove(key)
            elif not on:
                self.orbital_selection.append(key)
        elif kind is not None:
            chosen = self.selection if kind == "site" else self.bond_selection
            if io.key_ctrl:
                chosen ^= {key}
            else:
                chosen.add(key)
        self.order = [i for i in self.order if i in self.selection and i != key]
        if kind == "site" and key in self.selection:
            self.order.append(key)
        self.hits = [(i, s) for i, s in self.hits if i in self.selection and (i, s) != (key, shift)]
        if kind == "site" and key in self.selection:
            self.hits.append((key, shift))

    def ordered_hits(self) -> list[tuple[int, tuple[int, int, int]]]:
        """Selected images in click order, with zero shifts for bulk selections."""
        self.hits = [(i, s) for i, s in self.hits if i in self.selection]
        seen = {i for i, _ in self.hits}
        self.hits += [(i, (0, 0, 0)) for i in self.ordered_selection() if i not in seen]
        return list(self.hits)

    def ordered_selection(self) -> list[int]:
        """Selected sites, those clicked first in click order."""
        rest = sorted(self.selection - set(self.order))
        return [i for i in self.order if i in self.selection] + rest

    def select(self, site_id: int | None) -> None:
        """Click on a site in the outliner (or on nothing): as :meth:`select_hit`."""
        self.select_hit(None if site_id is None else ("site", site_id, (0, 0, 0)))

    def outliner(self) -> None:
        if self.document is None:
            return
        focused = imgui.is_window_focused(imgui.FocusedFlags_.root_and_child_windows)
        if focused and self.keys_free():
            self.scene_keys(in_view=False)
        structure, sheet = self.model()
        groups: dict[str, list] = {}
        for site in structure.sites:
            groups.setdefault(site.display_label, []).append(site)
        for name, sites in sorted(groups.items()):
            if not imgui.tree_node_ex(
                f"{name}  ({len(sites)})###{name}", imgui.TreeNodeFlags_.default_open
            ):
                continue
            for site in sites:
                imgui.push_id(site.id)
                visible = sheet.site(site).visible is not False
                changed, visible = imgui.checkbox("##visible", visible)
                if changed:
                    self.act(edits.set_visible, [site.id], visible)
                imgui.same_line()
                masked = self.view is not None and self.view.structure is not None
                masked = masked and site.id in self.view.structure.masked
                label = f"{site.display_label} {site.id}{'  (in a volume)' if masked else ''}"
                if imgui.selectable(f"{label}###site", site.id in self.selection)[0]:
                    self.select(site.id)
                imgui.pop_id()
            imgui.tree_pop()
        self.outliner_bonds()
        volumes = self.document.config.hide_volumes
        if volumes and imgui.tree_node_ex(
            f"Volumes  ({len(volumes)})###volumes", imgui.TreeNodeFlags_.default_open
        ):
            for volume in volumes:
                text = f"{volume.name}  ({volume.kind}{'' if volume.active else ', off'})"
                if imgui.selectable(f"{text}###{volume.name}", volume.name == self.volume)[0]:
                    self.select_hit(("volume", volume.name))
            imgui.tree_pop()
        axes = self.document.config.axes
        if axes and imgui.tree_node_ex(
            f"Axes  ({len(axes)})###axes", imgui.TreeNodeFlags_.default_open
        ):
            for item in axes:
                text = f"{item.name}{'  (hidden)' if item.name in self.hidden_axes else ''}"
                if imgui.selectable(f"{text}###axes:{item.name}", item.name == self.axes)[0]:
                    self.select_hit(("axes", item.name))
            imgui.tree_pop()

    def outliner_bonds(self) -> None:
        """The bonds the rules give (drawn or hidden), one row each, clipped to the rows in
        sight: a big cell has thousands."""
        if self.view is None or self.view.structure is None:
            return
        structure = self.view.structure
        found = structure.found_bonds[1]
        if not found or not imgui.tree_node_ex(f"Bonds  ({len(found)})###bonds", 0):
            return
        model = structure.model
        clipper = imgui.ListClipper()
        clipper.begin(len(found))
        while clipper.step():
            for row in range(clipper.display_start, clipper.display_end):
                bond = found[row]
                a, b = model.site(bond.a), model.site(bond.b)
                image = "'" if any(bond.shift) else ""
                drawn = bool(
                    structure.bonds.get(bond.key, None) and structure.bonds[bond.key].submobjects
                )
                text = (
                    f"{a.display_label} {a.id} - {b.display_label} {b.id}{image}"
                    f"  {bond.length:.3f} Å{'' if drawn else '  (hidden)'}"
                )
                if imgui.selectable(f"{text}###bond{row}", bond.key in self.bond_selection)[0]:
                    self.select_hit(("bond", bond.key))
        clipper.end()
        imgui.tree_pop()

    def properties(self) -> None:
        if self.document is None:
            return
        structure, sheet = self.model()
        ids = {s.id for s in structure.sites}
        chosen = sorted(self.selection & ids)
        axes = [a for a in self.document.config.axes if a.name == self.axes]
        if axes:  # first: aiming the axes at the selected sites needs both
            self.axes_editor(axes[0])
            if not chosen:
                return
        if not chosen:
            if self.orbital_selection and not self.bond_selection:
                for key in self.orbital_selection[-1:]:  # the last clicked, as in DS
                    self.orbital_properties(key)
            elif self.bond_selection:
                self.bond_properties()
            elif self.volume is not None:
                volume = next(
                    (v for v in self.document.config.hide_volumes if v.name == self.volume), None
                )
                if volume is not None:
                    self.volume_editor(volume)
            else:
                imgui.text_disabled(
                    "Click an atom, a bond, a volume's edge or local axes in the view."
                )
            return
        sites = [structure.site(i) for i in chosen]
        counts = Counter(s.display_label for s in sites)
        imgui.text(", ".join(f"{n}× {k}" for k, n in sorted(counts.items())))
        imgui.text_disabled(
            "IDs " + ", ".join(map(str, chosen[:12])) + (" ..." if len(chosen) > 12 else "")
        )

        imgui.separator_text("Sites")
        if imgui.button("Hide (H)"):
            self.act(edits.set_visible, chosen, False)
        imgui.same_line()
        if imgui.button("Show"):
            self.act(edits.set_visible, chosen, True)
        imgui.same_line()
        if imgui.button("Show all (Alt+H)"):
            self.act(edits.set_visible, [s.id for s in structure.sites], True)
        if imgui.button("Vacancy (Del)"):
            self.act(edits.make_vacancies, chosen)
        imgui.same_line()
        if imgui.button(f"Substitute with {self.element}"):
            self.act(edits.substitute, chosen, self.element)
        imgui.set_item_tooltip("Pick the element in the Elements panel.")
        imgui.same_line()
        if imgui.button("Restore"):
            self.act(edits.restore, chosen)
        imgui.set_item_tooltip("Drop the vacancy or substitution: the original atom returns.")

        imgui.separator_text("Bonds")
        imgui.begin_disabled(len(chosen) != 2)
        if imgui.button("Bond the two"):
            self.act(edits.add_bond, *chosen)
        imgui.end_disabled()
        imgui.same_line()
        if imgui.button("Hide bonds between"):
            self.act(lambda c: edits.hide_bonds(c, edits.bonds_within(c, chosen)))
        imgui.same_line()
        if imgui.button("Show bonds between"):
            self.act(edits.show_bonds, chosen)

        imgui.separator_text("Style of these sites")
        self.style_editor("sites", chosen, sheet.site(sites[0]))
        for species in sorted({s.species for s in sites if s.species}):
            imgui.separator_text(f"Style of every {species}")
            # a site no override names: the element's style alone
            bare = Site(id=-1, species=species, position=(0.0, 0.0, 0.0))
            self.style_editor("species", [species], sheet.site(bare))

    def axes_editor(self, axes) -> None:
        """Defect-Studio's defect axes section: origin, rotation (one undo step per drag),
        directions, aiming at the selection, global or crystal orientation, flip, delete."""
        name = axes.name
        imgui.push_id(f"axes:{name}")
        imgui.separator_text(f"{name}: local axes")
        changed, origin = imgui.drag_float3(
            "origin (Å)", list(axes.origin), 0.01, -1e4, 1e4, "%.3f"
        )
        if changed:
            moved = replace(axes, origin=_edited(axes.origin, origin))
            self.act(edits.set_axes, name, moved, preview=f"{name} origin")
        degrees = self.euler_draft if self.euler_draft is not None else list(axes.euler())
        changed, degrees = imgui.drag_float3("rotation (deg)", degrees, 0.5, -360, 360, "%.1f")
        if changed:
            self.act(edits.set_axes, name, axes.rotated_to(degrees), preview=f"{name} rotation")
        # typed angles stay while dragged: matrix -> angles may jump between equal triples
        self.euler_draft = list(degrees) if imgui.is_item_active() else None
        if imgui.tree_node("Directions"):
            for label in "xyz":
                imgui.text("{}: ({:.3f}, {:.3f}, {:.3f})".format(label, *getattr(axes, label)))
            imgui.tree_pop()
        chosen = sorted(self.selection)
        imgui.begin_disabled(not chosen)
        if imgui.button("z toward selection"):
            self.act(edits.aim_axes, name, "z", chosen)
        imgui.set_item_tooltip("The origin stays; z aims at the selected sites' centre (NV: N).")
        imgui.same_line()
        if imgui.button("x toward selection"):
            self.act(edits.aim_axes, name, "x", chosen)
        imgui.end_disabled()
        if imgui.button("Global axes"):
            self.act(edits.orient_axes, name, "global")
        imgui.same_line()
        if imgui.button("Crystal axes (z = c)"):
            self.act(edits.orient_axes, name, "crystal")
        imgui.set_item_tooltip("z along c, x toward a.")
        imgui.same_line()
        if imgui.button("Flip z"):
            self.act(edits.orient_axes, name, "flip")
        imgui.set_item_tooltip("z and x reversed (the axes stay right-handed).")
        imgui.separator_text("In the view")
        self.axes_length = imgui.drag_float("length (Å)", self.axes_length, 0.02, 0.1, 20.0)[1]
        self.axes_width = imgui.drag_float("width (px)", self.axes_width, 0.1, 0.5, 12.0)[1]
        shown = name not in self.hidden_axes
        changed, shown = imgui.checkbox("Show (H hides, Alt+H shows)", shown)
        if changed:
            self.hidden_axes ^= {name}
        imgui.text_disabled("1/2/3 look along x/y/z; Shift+1/2/3 along a/b/c.")
        if imgui.button("Delete (Del)"):
            self.act(edits.remove_axes, name)
            self.axes = None
        imgui.pop_id()

    def bond_properties(self) -> None:
        """Selected bonds: their lengths, hiding them, the bond radius of their pairs."""
        structure = self.view.structure if self.view is not None else None
        if structure is None:
            return
        found = {b.key: b for b in structure.found_bonds[1]}
        chosen = [found[k] for k in sorted(self.bond_selection) if k in found]
        model = structure.model
        imgui.text(f"{len(chosen)} bond{'s' if len(chosen) != 1 else ''}")
        for bond in chosen[:12]:
            a, b = model.site(bond.a), model.site(bond.b)
            image = "  (to an image)" if any(bond.shift) else ""
            imgui.text_disabled(
                f"{a.display_label} {a.id} - {b.display_label} {b.id}: {bond.length:.4f} Å{image}"
            )
        if len(chosen) > 12:
            imgui.text_disabled("...")
        if imgui.button("Hide (H)"):
            self.act(edits.hide_bonds, [b.key for b in chosen])
            self.bond_selection = set()
            return
        imgui.set_item_tooltip("Hidden bonds stay in the rules; Bonds > Show every hidden bond.")
        groups = {}  # style table and key -> (heading, a bond it styles)
        for bond in chosen:
            a, b = model.site(bond.a), model.site(bond.b)
            if a.is_vacancy or b.is_vacancy:
                atom = b if a.is_vacancy else a
                if atom.species:
                    title = f"Every {atom.species} bond to a vacancy"
                    groups.setdefault(("vacancy_bonds", atom.species), (title, bond))
            else:
                pair = pair_key(a.species, b.species)
                groups.setdefault(("bonds", pair), (f"Every {pair} bond", bond))
        for (table, name), (title, sample) in sorted(groups.items()):
            imgui.separator_text(title)
            imgui.push_id(f"{table}:{name}")
            radius = structure.sheet.bond(model, sample).radius
            changed, radius = imgui.drag_float("radius (Å)", radius, 0.002, 0.01, 1.0, "%.3f")
            if changed:
                self.act(
                    edits.set_style,
                    table,
                    [name],
                    preview=f"{table}:{name}radius",
                    radius=round(radius, 4),
                )
            if imgui.small_button("Reset"):
                self.act(edits.set_style, table, [name], radius=None)
            imgui.pop_id()

    def style_editor(self, table: str, keys, style) -> None:
        """Colour and radius for ``keys`` of a style table; drags are one undo step each."""
        owner = f"{table}:{','.join(map(str, keys))}"
        imgui.push_id(owner)
        changed, color = imgui.color_edit3("colour", list(style.color))
        if changed:
            self.act(
                edits.set_style,
                table,
                keys,
                preview=f"{owner}colour",
                color=tuple(round(c, 4) for c in color),
            )
        changed, radius = imgui.drag_float("radius (Å)", style.radius, 0.005, 0.05, 3.0, "%.3f")
        if changed:
            self.act(
                edits.set_style, table, keys, preview=f"{owner}radius", radius=round(radius, 4)
            )
        if imgui.small_button("Reset"):
            self.act(edits.set_style, table, keys, color=None, radius=None)
        imgui.set_item_tooltip("Back to the layers below (project defaults, global, package).")
        imgui.pop_id()

    def bonds(self) -> None:
        if self.document is None:
            return
        rules = self.document.config.bonds
        structure, _ = self.model()
        imgui.text_wrapped("Atoms bond when closer than scale × (sum of covalent radii).")
        changed, scale = imgui.drag_float("scale", rules.scale, 0.002, 0.5, 2.0, "%.3f")
        if changed:
            self.act(edits.set_bond_scale, round(scale, 4), preview="bond scale")
        species = sorted({s.species for s in structure.sites if s.species})
        for a, b in itertools.combinations_with_replacement(species, 2):
            pair = f"{a}-{b}" if a <= b else f"{b}-{a}"
            imgui.push_id(pair)
            own = pair in rules.pair_scale
            toggled, own = imgui.checkbox("##own", own)
            if toggled:
                self.act(edits.set_bond_scale, rules.scale if own else None, pair)
            imgui.same_line()
            imgui.begin_disabled(pair not in rules.pair_scale)
            value = rules.pair_scale.get(pair, rules.scale)
            changed, value = imgui.drag_float(pair, value, 0.002, 0.5, 2.0, "%.3f")
            if changed:
                self.act(edits.set_bond_scale, round(value, 4), pair, preview=f"scale {pair}")
            imgui.end_disabled()
            imgui.pop_id()
        imgui.text(f"{len(rules.manual)} manual, {len(rules.hidden)} hidden")
        imgui.begin_disabled(not rules.hidden)
        if imgui.button("Show every hidden bond"):
            self.act(edits.show_bonds, [s.id for s in structure.sites])
        imgui.end_disabled()

    def source(self) -> None:
        if self.document is None:
            return
        config = self.document.config
        source = config.source
        imgui.text_wrapped(str(source.path))
        if self.form is None:
            frame = -1 if source.frame is None else source.frame
            self.form = {"format": source.format or "", "frame": frame}
        state = self.form
        state["format"] = imgui.input_text("format", state["format"])[1]
        imgui.set_item_tooltip("ASE format name, e.g. vasp, cif, xyz, extxyz; empty: guess.")
        state["frame"] = imgui.input_int("frame", state["frame"])[1]
        imgui.set_item_tooltip("Frame of a multi-frame file; -1 reads the last one.")
        if imgui.button("Read again"):
            frame = None if state["frame"] == -1 else state["frame"]
            self.act(edits.set_source, state["format"], frame)
        imgui.text_disabled(f"supercell {tuple(config.supercell)} (set in the YAML)")
        imgui.set_item_tooltip("Changing it here would renumber the images under existing edits.")

    def volumes(self) -> None:
        """Hide volumes (SPEC D24): add, pick, edit; start values for their animation."""
        if self.document is None:
            return
        for kind in KINDS:
            if imgui.button(f"Add {kind}"):
                self.act(edits.add_volume, kind, sorted(self.selection))
                self.volume = self.document.config.hide_volumes[-1].name
            imgui.set_item_tooltip("Anchored on the selected sites, or at the structure's centre.")
            imgui.same_line()
        imgui.new_line()
        changed, self.show_start = imgui.checkbox("Show where animations start", self.show_start)
        if changed:
            self.shown = None
        config = self.document.config
        for volume in config.hide_volumes:
            imgui.push_id(volume.name)
            changed, active = imgui.checkbox("##active", volume.active)
            if changed:
                self.act(edits.set_volume, volume.name, active=active)
            imgui.set_item_tooltip("Switches the cut on or off.")
            imgui.same_line()
            if imgui.selectable(volume.name, volume.name == self.volume)[0]:
                self.volume = volume.name
            imgui.pop_id()
        chosen = [v for v in config.hide_volumes if v.name == self.volume]
        if chosen:
            self.volume_editor(chosen[0])

    def volume_editor(self, volume) -> None:
        name = volume.name
        imgui.push_id(f"volume:{name}")
        imgui.separator_text(f"{name}: {volume.kind}, {volume.frame}")
        unit = "Å" if volume.frame == "angstrom" else "cell"

        def drag(label, value, field, low=0.0):
            many = isinstance(value, tuple)
            widget = imgui.drag_float3 if many else imgui.drag_float
            changed, new = widget(
                f"{label} ({unit})", list(value) if many else value, 0.01, low, 1e4, "%.3f"
            )
            if changed:
                new = tuple(round(x, 4) for x in new) if many else round(new, 4)
                self.act(edits.set_volume, name, preview=f"{name} {field}", **{field: new})

        changed, invert = imgui.checkbox("hide outside instead", volume.invert)
        if changed:
            self.act(edits.set_volume, name, invert=invert)
        if volume.radius is not None:
            drag("radius", volume.radius, "radius")
        if volume.half_sides is not None:
            drag("half sides", volume.half_sides, "half_sides")
        if volume.half_height is not None:
            drag("half height", volume.half_height, "half_height")
        if volume.anchor:
            imgui.text_disabled(f"centre: sites {', '.join(map(str, volume.anchor))}")
        else:
            drag("centre", volume.center, "center", low=-1e4)
        chosen = sorted(self.selection)
        imgui.begin_disabled(not chosen)
        if imgui.button("Centre on selection"):
            self.act(edits.centre_volume, name, chosen)
        imgui.set_item_tooltip("Move the centre to the selected sites' middle, once.")
        imgui.same_line()
        imgui.begin_disabled(volume.frame != "angstrom")
        if imgui.button("Anchor on selection"):
            self.act(edits.anchor_volume, name, chosen)
        imgui.end_disabled()
        imgui.set_item_tooltip(
            "The centre follows the selected sites from now on (a volume in Å only)."
        )
        imgui.end_disabled()
        changed, turn = imgui.drag_float3(
            "rotation (deg)", list(volume.rotation), 0.5, -360, 360, "%.1f"
        )
        if changed:
            turn = tuple(round(x, 2) for x in turn)
            self.act(edits.set_volume, name, preview=f"{name} rotation", rotation=turn)
        imgui.separator_text("Animation")
        if volume.start:
            shown = ", ".join(f"{k} {v}" for k, v in volume.start.items())
            imgui.text_wrapped(f"starts from {shown}")
        else:
            imgui.text_disabled("no start values: the volume does not animate")
        if imgui.button("Use these values as the start"):
            self.act(edits.set_volume_start, name)
        imgui.set_item_tooltip(
            "Shape the volume as the animation should begin, press this, then shape it as it "
            "should end. MoveHideVolume runs between the two."
        )
        imgui.same_line()
        imgui.begin_disabled(not volume.start)
        if imgui.button("Clear start"):
            self.act(edits.clear_volume_start, name)
        imgui.end_disabled()
        imgui.separator()
        if imgui.button("Delete volume"):
            self.act(edits.remove_volume, name)
            self.volume = None
        imgui.pop_id()

    def elements(self) -> None:
        """The periodic table (Defect-Studio's element catalog): click picks the element for
        "Substitute"; cells coloured by the package style or by textbook category."""
        if imgui.radio_button("Style colour", not self.category_colors):
            self.category_colors = False
        imgui.same_line()
        if imgui.radio_button("Category", self.category_colors):
            self.category_colors = True
        imgui.same_line()
        imgui.text_disabled(f"   chosen: {self.element}")
        style = imgui.get_style()
        spacing = imgui.ImVec2(style.item_spacing.x + 3, style.item_spacing.y + 3)
        widest = imgui.calc_text_size("Mg")
        cell = imgui.ImVec2(
            widest.x + style.frame_padding.x * 4, widest.y + style.frame_padding.y * 2
        )
        avail = imgui.get_content_region_avail().x
        if 18 * cell.x + 17 * spacing.x > avail:  # narrow panel: smaller cells, same layout
            cell.x = max(18.0, (avail - 17 * spacing.x) / 18)
        colors = package_layer().species
        start = imgui.get_cursor_screen_pos()
        draw = imgui.get_window_draw_list()
        for z in range(1, 119):
            symbol = chemical_symbols[z]
            row, column = table_position(z)
            imgui.set_cursor_screen_pos(
                imgui.ImVec2(
                    start.x + column * (cell.x + spacing.x), start.y + row * (cell.y + spacing.y)
                )
            )
            if self.category_colors:
                rgb = CATEGORY_COLORS[category(z)]
            else:
                own = colors.get(symbol)
                rgb = own.color if own is not None and isinstance(own.color, tuple) else (0.55,) * 3
            light = 0.299 * rgb[0] + 0.587 * rgb[1] + 0.114 * rgb[2] > 0.6  # Rec. 601
            fill = imgui.ImVec4(*rgb, 1.0)
            for slot in (imgui.Col_.button, imgui.Col_.button_hovered, imgui.Col_.button_active):
                imgui.push_style_color(slot, fill)
            ink = (0.05, 0.05, 0.05, 1.0) if light else (0.95, 0.95, 0.95, 1.0)
            imgui.push_style_color(imgui.Col_.text, imgui.ImVec4(*ink))
            if imgui.button(symbol, cell):
                self.element = symbol
            imgui.pop_style_color(4)
            if symbol == self.element:
                draw.add_rect(
                    imgui.get_item_rect_min(),
                    imgui.get_item_rect_max(),
                    imgui.IM_COL32(255, 215, 0, 255),
                    0.0,
                    2.5,
                )
            imgui.set_item_tooltip(f"{symbol}, Z = {z}: {category(z)}")


def runner(studio: Studio) -> hello_imgui.RunnerParams:
    """Window, docking layout and callbacks of the studio."""
    params = hello_imgui.RunnerParams()
    params.platform_backend_type = hello_imgui.PlatformBackendType.glfw
    params.renderer_backend_type = hello_imgui.RendererBackendType.open_gl3
    params.app_window_params.window_title = "Physics Studio"
    params.app_window_params.window_geometry.size = (1600, 960)
    params.ini_folder_type = hello_imgui.IniFolderType.app_user_config_folder
    params.ini_filename = "physics-manim/studio.ini"
    window = params.imgui_window_params
    window.default_imgui_window_type = (
        hello_imgui.DefaultImGuiWindowType.provide_full_screen_dock_space
    )
    window.show_menu_bar = True
    window.show_status_bar = True
    params.callbacks.post_init = studio.post_init
    params.callbacks.show_gui = studio.frame
    params.callbacks.show_menus = studio.menus
    params.callbacks.show_status = studio.status
    params.callbacks.confirm_exit = studio.confirm_exit
    params.callbacks.setup_imgui_style = theme.apply
    params.callbacks.load_additional_fonts = theme.load_fonts
    params.docking_params.docking_splits = [
        hello_imgui.DockingSplit("MainDockSpace", "Left", imgui.Dir.left, 0.17),
        hello_imgui.DockingSplit("MainDockSpace", "Right", imgui.Dir.right, 0.27),
        hello_imgui.DockingSplit("MainDockSpace", "Bottom", imgui.Dir.down, 0.25),
        hello_imgui.DockingSplit("Right", "RightBottom", imgui.Dir.down, 0.45),
    ]
    params.docking_params.dockable_windows = [
        hello_imgui.DockableWindow("Outliner", "Left", studio.outliner),
        hello_imgui.DockableWindow("Viewport", "MainDockSpace", studio.viewport),
        hello_imgui.DockableWindow("Properties", "Right", studio.properties),
        hello_imgui.DockableWindow("Bonds", "RightBottom", studio.bonds),
        hello_imgui.DockableWindow("Source", "RightBottom", studio.source),
        hello_imgui.DockableWindow("Volumes", "RightBottom", studio.volumes),
        hello_imgui.DockableWindow("Orbitals", "RightBottom", studio.orbitals),
        hello_imgui.DockableWindow("Elements", "Bottom", studio.elements),
    ]
    return params


def run(path: str | None = None) -> None:
    hello_imgui.run(runner(Studio(path)))
