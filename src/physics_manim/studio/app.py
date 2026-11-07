"""Physics Studio: edit a scene config over the same picture a film renders (SPEC D15).

Panels ported in trimmed form from Defect-Studio: outliner, object properties, bond settings,
element catalog, viewport mouse, undo. Every change goes through :mod:`.document`; this module
only draws widgets and turns clicks into those edits.
"""

from __future__ import annotations

import itertools
from collections import Counter
from pathlib import Path

import pyglet

pyglet.options["shadow_window"] = False  # manimgl's hidden pyglet window would steal focus

from ase.data import atomic_numbers, chemical_symbols
from imgui_bundle import hello_imgui, imgui
from imgui_bundle import portable_file_dialogs as pfd

from physics_manim.core.elements import table_position
from physics_manim.core.structure import Site
from physics_manim.core.style import package_layer
from physics_manim.core.volumes import KINDS
from physics_manim.studio import document as edits
from physics_manim.studio.document import Document
from physics_manim.studio.viewport import SharedCamera, Viewport, film_camera

ASPECT = 16 / 9  # manimgl's frame; the film's picture is scaled to fit the panel
SELECTED = imgui.ImVec4(1.0, 0.65, 0.1, 1.0)
HOVERED = imgui.ImVec4(1.0, 1.0, 1.0, 0.6)
CONFIG_FILTER = ["Scene config", "*.yaml *.yml"]


def _u32(color: imgui.ImVec4) -> int:
    return imgui.color_convert_float4_to_u32(color)


class Studio:
    def __init__(self, path: str | None = None):
        self.document: Document | None = None
        self.selection: set[int] = set()
        self.element = "N"  # chosen in the element catalog, used by "Substitute"
        self.message = ""  # the last error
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
        self.volume = None  # the hide volume edited in the Volumes panel
        self.show_start = False  # draw the hide volumes where their animations start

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

    def select(self, site_id: int | None) -> None:
        """Click on a site (or on nothing): Ctrl toggles, Shift adds, else select only it."""
        io = imgui.get_io()
        if io.key_ctrl and site_id is not None:
            self.selection ^= {site_id}
        elif io.key_shift and site_id is not None:
            self.selection.add(site_id)
        elif not io.key_ctrl and not io.key_shift:
            self.selection = set() if site_id is None else {site_id}

    # --- frame -------------------------------------------------------------------------------

    def post_init(self) -> None:
        self.view = Viewport(SharedCamera(**film_camera()))
        if self.start:
            self.open(self.start)

    def frame(self) -> None:
        """Runs every frame before the panels: shortcuts and ending continuous edits."""
        self.ask_about_changes()
        document = self.document
        if document is None:
            return
        if document.preview is not None and not (
            imgui.is_any_mouse_down() or imgui.is_any_item_active()
        ):
            document.commit()
            self.dragging = None
        io = imgui.get_io()
        if io.want_text_input or self.pending is not None:
            return
        key = imgui.is_key_pressed
        if io.key_ctrl and key(imgui.Key.z):
            document.commit()
            document.redo() if io.key_shift else document.undo()
        elif io.key_ctrl and key(imgui.Key.y):
            document.commit()
            document.redo()
        elif io.key_ctrl and key(imgui.Key.s):
            self.save()
        elif io.key_ctrl and key(imgui.Key.a):
            self.selection = {s.id for s in self.model()[0].sites}
        elif key(imgui.Key.h) and io.key_alt:
            self.act(edits.set_visible, [s.id for s in self.model()[0].sites], True)
        elif key(imgui.Key.h) and self.selection:
            self.act(edits.set_visible, sorted(self.selection), False)
        elif key(imgui.Key.delete) and self.selection:
            self.act(edits.make_vacancies, sorted(self.selection))
        elif key(imgui.Key.escape):
            self.selection = set()
        elif key(imgui.Key.home) and self.view is not None:
            self.view.home()

    def menus(self) -> None:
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
            imgui.end_menu()
        if imgui.begin_menu("Camera"):
            if imgui.menu_item_simple("Reset view", "Home", enabled=self.view is not None):
                self.view.home()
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
        if self.homed is not self.document:
            view.home()
            self.homed = self.document
        stale = self.shown is not config  # the picture is of an earlier state
        texture = view.render()

        avail = imgui.get_content_region_avail()
        width = max(1.0, min(avail.x, avail.y * ASPECT))
        height = width / ASPECT
        corner = imgui.get_cursor_screen_pos()
        corner = imgui.ImVec2(corner.x + (avail.x - width) / 2, corner.y + (avail.y - height) / 2)
        imgui.set_cursor_screen_pos(corner)
        self.view_box = (corner.x, corner.y, width, height)
        imgui.invisible_button(
            "view",
            imgui.ImVec2(width, height),
            imgui.ButtonFlags_.mouse_button_left | imgui.ButtonFlags_.mouse_button_middle,
        )
        hovered, active = imgui.is_item_hovered(), imgui.is_item_active()
        draw = imgui.get_window_draw_list()
        end = imgui.ImVec2(corner.x + width, corner.y + height)
        tint = _u32(imgui.ImVec4(0.45, 0.45, 0.45, 1) if stale else imgui.ImVec4(1, 1, 1, 1))
        draw.add_image(
            imgui.ImTextureRef(texture), corner, end, imgui.ImVec2(0, 1), imgui.ImVec2(1, 0), tint
        )
        if stale:  # no picking against a picture that is not the document
            draw.add_text(corner, _u32(imgui.ImVec4(1, 0.5, 0.4, 1)), "  not the current state")
            return

        io = imgui.get_io()
        mouse = io.mouse_pos

        def to_view(p) -> tuple[float, float]:
            return 2 * (p.x - corner.x) / width - 1, 1 - 2 * (p.y - corner.y) / height

        if hovered and io.mouse_wheel:
            view.zoom(io.mouse_wheel)
        drag = io.mouse_delta.x / width, io.mouse_delta.y / height
        middle = imgui.is_mouse_down(2)
        touch = io.key_alt and imgui.is_mouse_down(0)
        if active and (middle or touch) and drag != (0.0, 0.0):
            if io.key_shift:
                view.pan(*drag)
            else:
                view.orbit(*drag)
        if hovered and imgui.is_mouse_clicked(0) and not io.key_alt:
            self.select(view.pick(*to_view(mouse)))

        structure = view.structure.model
        hover = view.pick(*to_view(mouse)) if hovered else None
        for site_id, color in [(hover, HOVERED)] + [(i, SELECTED) for i in self.selection]:
            if site_id is None or site_id not in view.structure.atoms:
                continue
            site = structure.site(site_id)
            scale = view.project(view.structure.site_point(site_id))[3]
            radius = view.structure.sheet.site(site).radius * view.structure.scale_factor * scale
            draw.add_circle(self.screen_point(site_id), radius * width / 2 + 3, _u32(color), 0, 2)
        for volume in config.hide_volumes:  # outlines over the picture: not part of the film
            state = volume.started() if self.show_start else volume
            bright = 1.0 if volume.name == self.volume else 0.45
            color = _u32(imgui.ImVec4(0.0, 1.0, 1.0, bright if volume.active else 0.2))
            for polyline in state.outline(structure):
                points = []
                for p in polyline:
                    x, y, _, _ = view.project(view.structure.point(p))
                    points.append(
                        imgui.ImVec2(
                            corner.x + (x + 1) * width / 2, corner.y + (1 - y) * height / 2
                        )
                    )
                draw.add_polyline(points, color, 1.5, 0)

    def screen_point(self, site_id: int) -> imgui.ImVec2:
        """Where the view draws a site's centre, in window coordinates."""
        x0, y0, width, height = self.view_box
        x, y, _, _ = self.view.project(self.view.structure.site_point(site_id))
        return imgui.ImVec2(x0 + (x + 1) * width / 2, y0 + (1 - y) * height / 2)

    def outliner(self) -> None:
        if self.document is None:
            return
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

    def properties(self) -> None:
        if self.document is None:
            return
        structure, sheet = self.model()
        ids = {s.id for s in structure.sites}
        chosen = sorted(self.selection & ids)
        if not chosen:
            imgui.text_disabled("Click an atom in the view or the outliner.")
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
        avail = imgui.get_content_region_avail()
        spacing = imgui.get_style().item_spacing.x
        cell = max(18.0, min(40.0, (avail.x - 17 * spacing) / 18))
        colors = package_layer().species
        start = imgui.get_cursor_screen_pos()
        for z in range(1, 119):
            symbol = chemical_symbols[z]
            row, column = table_position(z)
            imgui.set_cursor_screen_pos(
                imgui.ImVec2(
                    start.x + column * (cell + spacing), start.y + row * (cell * 0.8 + spacing)
                )
            )
            rgb = colors[symbol].color if symbol in colors and colors[symbol].color else (0.4,) * 3
            chosen = symbol == self.element
            imgui.push_style_color(imgui.Col_.button, imgui.ImVec4(*rgb, 1.0 if chosen else 0.45))
            imgui.push_style_color(
                imgui.Col_.text, imgui.ImVec4(0, 0, 0, 1) if chosen else imgui.ImVec4(1, 1, 1, 1)
            )
            if imgui.button(symbol, imgui.ImVec2(cell, cell * 0.8)):
                self.element = symbol
            imgui.pop_style_color(2)
            imgui.set_item_tooltip(f"{symbol} (Z = {atomic_numbers[symbol]})")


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
        hello_imgui.DockableWindow("Elements", "Bottom", studio.elements),
    ]
    return params


def run(path: str | None = None) -> None:
    hello_imgui.run(runner(Studio(path)))
