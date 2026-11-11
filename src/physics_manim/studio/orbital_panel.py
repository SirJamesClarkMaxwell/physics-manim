"""Orbitals as Defect-Studio scene objects (F6e E1): the Add > Orbital menu
(``RendererPanelOrbitalMenu.cpp``), the orbital list and the properties of the selected
orbital (``ObjectPropertiesPanelOrbital.cpp``)."""

from __future__ import annotations

from dataclasses import replace

import numpy as np
from imgui_bundle import imgui

from physics_manim.core.config import (
    PRESET_MEMBERS,
    SINGLE_CENTER_PRESETS,
    Combination,
    PresetOrbital,
    change_preset,
)
from physics_manim.core.style import Iso, orbital_drawing
from physics_manim.studio import document as edits

ALL_PRESETS = [p for _, group in edits.PRESET_GROUPS for p in group]
ISO_MODES = ("enclosed", "fraction", "absolute")
RESOLUTIONS = (24, 32, 48, 64, 96)


from physics_manim.studio.preferences import help_marker


class OrbitalPanelMixin:
    # --- Add > Orbital (DS DrawOrbitalAddMenu) ---------------------------------------------

    def orbital_add_menu(self) -> None:
        """The catalogue: one orbital per selected atom (or per two atoms for a two-centre
        preset), members in a submenu with "All lobes"; added orbitals become the selection."""
        if self.document is None:
            return
        config = self.document.config
        structure = self.model()[0]
        hits = [(i, s) for i, s in self.ordered_hits() if not structure.site(i).is_vacancy]
        sites = [i for i, _ in hits]
        imgui.begin_disabled(not hits)
        label = (
            "Anchor on the selected atoms (none selected)"
            if not hits
            else f"Anchor on {len(hits)} selected atom{'s' if len(hits) > 1 else ''}"
        )
        _, self.orbital_anchor = imgui.checkbox(label, self.orbital_anchor)
        imgui.end_disabled()
        anchor = self.orbital_anchor and bool(hits)
        imgui.set_next_item_width(90)
        _, self.orbital_z = imgui.input_float("Z for shells outside the table", self.orbital_z)
        imgui.set_item_tooltip(
            "Clementi-Raimondi covers occupied shells only (D17); other shells and free "
            "orbitals need an explicit Z. 0 = none."
        )
        z = self.orbital_z if self.orbital_z > 0 else None
        if not anchor:
            imgui.text_disabled("The orbital goes to the centre of the view (needs Z).")
        for group, presets in edits.PRESET_GROUPS:
            imgui.separator_text(group)
            for preset in presets:
                two = preset not in SINGLE_CENTER_PRESETS
                need = ""
                if two and (not anchor or len(hits) != 2):
                    need = " (needs 2 atoms)"
                elif anchor and z is None:
                    missing = edits.missing_charges(config, preset, sites)
                    need = f" (needs Z: {', '.join(missing)})" if missing else ""
                elif not anchor and z is None:
                    need = " (needs Z)"
                text = edits.PRESET_LABELS[preset] + need
                members = range(len(PRESET_MEMBERS[preset]))
                imgui.begin_disabled(bool(need))
                if len(members) == 1:
                    if imgui.menu_item_simple(text):
                        self.add_orbitals(preset, [0], hits, anchor, z)
                elif imgui.begin_menu(text):
                    for member in members:
                        if imgui.menu_item_simple(edits.preset_member_label(preset, member)):
                            self.add_orbitals(preset, [member], hits, anchor, z)
                    imgui.separator()
                    groups = (len(hits) if anchor and not two else 1) or 1
                    if imgui.menu_item_simple(f"All lobes ({len(members) * groups})"):
                        self.add_orbitals(preset, list(members), hits, anchor, z)
                    imgui.end_menu()
                imgui.end_disabled()

    def add_orbitals(self, preset, members, hits, anchor: bool, z) -> None:
        before = {o.id for o in self.document.config.orbitals}
        if anchor and preset in SINGLE_CENTER_PRESETS:
            self.act(
                edits.add_presets,
                preset,
                members,
                [[h] for h in hits],
                z,
                radial=self.preferences.orbital_radial,
            )
        elif anchor:
            self.act(
                edits.add_presets,
                preset,
                members,
                [hits],
                z,
                radial=self.preferences.orbital_radial,
            )
        else:
            centre = self.view.structure.origin + (
                self.view.frame.get_center() / self.view.structure.scale_factor
            )
            n = max(2, edits.configs.preset_minimum(preset))
            self.act(
                edits.add_free_preset,
                preset,
                members,
                centre,
                n,
                z,
                radial=self.preferences.orbital_radial,
            )
        added = [o.id for o in self.document.config.orbitals if o.id not in before]
        if added:  # DS: the new orbitals are selected, the atoms are not
            self.orbital_selection = added
            self.selection, self.bond_selection, self.hits, self.order = set(), set(), [], []

    def orbital_add_popup(self) -> None:
        """The same menu under the vertical toolbar's "add orbital" button."""
        if self.want_orbital_menu:
            imgui.open_popup("##add orbital")
            self.want_orbital_menu = False
        if imgui.begin_popup("##add orbital"):
            self.orbital_add_menu()
            imgui.end_popup()

    # --- the list ------------------------------------------------------------------------------

    def orbitals(self) -> None:
        """Orbital records (SPEC D17): visibility, selection and linear combinations. New
        orbitals come from Add > Orbital (Shift+A, a right click or the toolbar)."""
        if self.document is None:
            return
        config = self.document.config
        if imgui.button("Add orbital..."):
            self.want_orbital_menu = True
        imgui.set_item_tooltip("Defect-Studio's catalogue; also Shift+A > Orbital.")
        imgui.separator_text("Orbitals")
        if not config.orbitals:
            imgui.text_disabled("None yet.")
        sheet = config.style_sheet()
        for record in config.orbitals:
            imgui.push_id(record.id)
            visible = sheet.orbital(record.id).visible is not False
            changed, visible = imgui.checkbox("##visible", visible)
            if changed:
                self.act(edits.set_orbital_style, record.id, visible=visible)
            imgui.same_line()
            on = record.id in self.orbital_selection
            if imgui.selectable(record.id, on)[0]:
                if imgui.get_io().key_ctrl:
                    if on:
                        self.orbital_selection.remove(record.id)
                    else:
                        self.orbital_selection.append(record.id)
                else:
                    self.orbital_selection = [record.id]
            imgui.pop_id()
        picked = self.orbital_selection
        imgui.begin_disabled(len(picked) < 2)
        if imgui.button("Combine: sum"):
            self.act(edits.add_combination, [(i, 1.0) for i in picked])
        imgui.same_line()
        imgui.begin_disabled(len(picked) != 2)
        if imgui.button("Combine: difference"):
            self.act(edits.add_combination, [(picked[0], 1.0), (picked[1], -1.0)])
        imgui.end_disabled()
        imgui.end_disabled()
        imgui.set_item_tooltip("Ctrl + click picks several orbitals; normalised when drawn.")

    # --- properties (DS ObjectPropertiesPanelOrbital) ---------------------------------------

    def orbital_properties(self, key: str) -> None:
        config = self.document.config
        record = next((o for o in config.orbitals if o.id == key), None)
        if record is None:
            return
        imgui.push_id(f"orbital:{key}")
        imgui.text(key)
        if isinstance(record, PresetOrbital):
            self.preset_fields(record)
        else:
            self.legacy_fields(record)
        if not isinstance(record, Combination):
            models = ("slater", "hydrogenic")
            changed, index = imgui.combo(
                "radial", models.index(record.radial), ["Slater", "hydrogenic"]
            )
            imgui.same_line()
            imgui.text_disabled("(?)")
            imgui.set_item_tooltip(
                "Slater: no radial nodes, textbook shapes; hydrogenic: exact one-electron radial nodes"
            )
            if changed:
                self.act(edits.set_orbital_record, key, replace(record, radial=models[index]))
        self.orbital_look(key, record)
        if imgui.button("Delete orbital (Del)"):
            self.delete_orbitals([key])
        imgui.pop_id()

    def preset_fields(self, record: PresetOrbital) -> None:
        structure = self.model()[0]
        key = record.id

        def put(new, preview=None):
            self.act(edits.set_orbital_record, key, new, preview=preview)

        labels = [edits.PRESET_LABELS[p] for p in ALL_PRESETS]
        changed, index = imgui.combo("preset", ALL_PRESETS.index(record.preset), labels)
        if changed:
            put(change_preset(record, ALL_PRESETS[index], structure))
        members = [
            edits.preset_member_label(record.preset, m)
            for m in range(len(PRESET_MEMBERS[record.preset]))
        ]
        if len(members) > 1:
            changed, member = imgui.combo("lobe", record.member, members)
            if changed:
                put(replace(record, member=member))
        minimum = edits.configs.preset_minimum(record.preset)
        z_dragging = False
        for i, center in enumerate(record.centers):
            imgui.push_id(i)
            where = (
                f"atom {center.site}" + (f" {center.shift}" if any(center.shift) else "")
                if center.site is not None
                else "free ({:.2f}, {:.2f}, {:.2f}) Å".format(*center.position)
            )
            imgui.separator_text(f"centre {i + 1}: {where}")
            anchored = center.site is not None
            changed, keep = imgui.checkbox("anchored to the atom", anchored)
            if changed and not keep:
                self.act(edits.detach_orbital, key, i)
            imgui.set_item_tooltip("Detach: the centre stays where it is (DS; G also detaches).")
            help_marker("Anchoring follows the atom; detach to keep a fixed position in space.")
            if not anchored:
                changed, position = imgui.drag_float3(
                    "position (Å)", list(center.position), 0.01, -1e4, 1e4, "%.3f"
                )
                if changed:
                    centers = list(record.centers)
                    centers[i] = replace(center, position=tuple(position))
                    put(replace(record, centers=tuple(centers)), preview=f"{key} position {i}")
            n = center.shell(structure, record.preset)
            imgui.set_next_item_width(90)
            changed, n_new = imgui.input_int("n", n)
            if changed and n_new >= minimum:
                centers = list(record.centers)
                centers[i] = replace(center, n=n_new)
                put(replace(record, centers=tuple(centers)))
            help_marker("Principal quantum number: larger n usually makes the orbital larger.")
            table = center.z is None
            imgui.same_line()
            changed, use_table = imgui.checkbox("Z from table", table)
            imgui.set_item_tooltip("Clementi-Raimondi, per atom and subshell (D17)")
            if changed and anchored:
                centers = list(record.centers)
                centers[i] = replace(center, z=None if use_table else 1.0)
                try:
                    put(replace(record, centers=tuple(centers)))
                except ValueError as error:
                    self.message = str(error)
            if not table and not isinstance(center.z, tuple):
                imgui.set_next_item_width(90)
                changed, z = imgui.drag_float("Z", float(center.z), 0.01, 0.05, 100.0, "%.3f")
                z_dragging |= imgui.is_item_active()
                help_marker("Effective nuclear charge: larger Z pulls the orbital in.")
                if changed:
                    centers = list(record.centers)
                    centers[i] = replace(center, z=round(z, 4))
                    put(replace(record, centers=tuple(centers)), preview=f"{key} Z {i}")
            imgui.pop_id()
        if z_dragging or (self.dragging or "").startswith(f"{key} Z"):
            self.preview_orbital(key, z_dragging)
        imgui.separator_text("orientation")
        two = record.preset not in SINGLE_CENTER_PRESETS
        imgui.begin_disabled(two)
        changed, rotation = imgui.drag_float3(
            "rotation (deg)", list(record.rotation), 0.5, -360, 360, "%.1f"
        )
        imgui.end_disabled()
        if two:
            imgui.set_item_tooltip("A two-centre orbital follows its bond (DS).")
        if changed:
            put(replace(record, rotation=tuple(rotation)), preview=f"{key} rotation")
        changed, flipped = imgui.checkbox("flip phase", record.phase_flipped)
        help_marker("Swap the positive and negative phases without changing density.")
        if changed:
            put(replace(record, phase_flipped=flipped))

    def legacy_fields(self, record) -> None:
        """Edit the original record through the same transaction as preset properties."""
        for name, value in vars(record).items():
            if name == "id":
                continue
            if name in ("direction", "partner"):
                imgui.text_disabled(f"{name}: {value}")
                continue
            preview = None
            if name in ("site", "n", "l", "m"):
                changed, value = imgui.input_int(name, value)
            elif name == "z_eff":
                changed, table = imgui.checkbox("Z from table", value is None)
                if changed:
                    value = None if table else 1.0
                elif value is not None:
                    changed, value = imgui.drag_float("Z", float(value), 0.01, 0.05, 100.0, "%.3f")
                    self.preview_orbital(record.id, imgui.is_item_active())
                    preview = f"{record.id} Z"
            elif name == "antibonding":
                changed, value = imgui.checkbox(name, value)
            elif name == "hybrid":
                kinds = list(edits.configs.HYBRIDS)
                changed, index = imgui.combo(name, kinds.index(value), kinds)
                value = kinds[index]
            elif name == "normal":
                changed, enabled = imgui.checkbox("explicit normal", value is not None)
                if changed:
                    value = (1.0, 0.0, 0.0) if enabled else None
                elif value is not None:
                    changed, value = imgui.drag_float3(name, list(value), 0.01)
                    value = tuple(value)
                    preview = f"{record.id} normal"
            elif isinstance(record, Combination) and name == "terms":
                for i, (ref, coefficient) in enumerate(value):
                    earlier = [o.id for o in self.document.config.orbitals]
                    earlier = earlier[: earlier.index(record.id)]
                    ref_changed, index = imgui.combo(f"orbital##{i}", earlier.index(ref), earlier)
                    changed, coefficient = imgui.drag_float(f"coefficient##{i}", coefficient, 0.01)
                    if changed or ref_changed:
                        terms = list(record.terms)
                        terms[i] = (earlier[index], coefficient)
                        self.act(
                            edits.set_orbital_record,
                            record.id,
                            replace(record, terms=tuple(terms)),
                            preview=None if ref_changed else f"{record.id} term {i}",
                        )
                        record = next(o for o in self.document.config.orbitals if o.id == record.id)
                continue
            else:
                continue
            if name in ("n", "l", "m", "z_eff"):
                help_marker(
                    {
                        "n": "Principal quantum number: controls radial size and nodes.",
                        "l": "Angular momentum: s=0, p=1, d=2; l must be smaller than n.",
                        "m": "Real angular harmonic: selects orientation, from -l to l.",
                        "z_eff": "Effective nuclear charge: larger Z pulls the orbital in.",
                    }[name]
                )
            if changed:
                self.act(
                    edits.set_orbital_record,
                    record.id,
                    replace(record, **{name: value}),
                    preview=preview,
                )
                record = next(o for o in self.document.config.orbitals if o.id == record.id)

    def orbital_look(self, key: str, record) -> None:
        from physics_manim.gl.structure import ORBITAL_COLORS

        style = self.document.config.style_sheet().orbital(key)
        kind = "preset" if isinstance(record, PresetOrbital) else "legacy"
        drawing = orbital_drawing(kind, style)
        imgui.separator_text("look")
        mode = "absolute" if drawing.isovalue is not None else drawing.iso.mode
        changed, index = imgui.combo("iso", ISO_MODES.index(mode), list(ISO_MODES))
        imgui.set_item_tooltip(
            "enclosed: the surface holds this share of the probability (both phases show);\n"
            "fraction: this share of the peak |psi| (DS isoFraction); absolute: |psi| in Å^-3/2"
        )
        if changed and ISO_MODES[index] != mode:
            new = ISO_MODES[index]
            if new == "absolute":
                self.act(edits.set_orbital_style, key, iso=None, isovalue=0.05)
            else:
                value = 0.9 if new == "enclosed" else 0.2
                self.act(edits.set_orbital_style, key, iso=Iso(new, value), isovalue=None)
        help_marker(
            "Enclosed: probability share; fraction: peak amplitude share; absolute: amplitude in angstrom^-3/2."
        )
        dragging = False
        if mode == "absolute":
            changed, level = imgui.drag_float(
                "isovalue", drawing.isovalue, 0.001, 0.0005, 5.0, "%.4f"
            )
            dragging = imgui.is_item_active()
            if changed and level > 0:
                self.act(
                    edits.set_orbital_style, key, preview=f"{key} iso", isovalue=round(level, 5)
                )
        else:
            changed, value = imgui.slider_float("iso value", drawing.iso.value, 0.01, 0.99)
            dragging = imgui.is_item_active()
            if changed:
                iso = Iso(drawing.iso.mode, round(float(np.clip(value, 0.01, 0.99)), 4))
                self.act(edits.set_orbital_style, key, preview=f"{key} iso", iso=iso)
        help_marker("The surface joins points at this orbital amplitude or probability threshold.")
        if dragging or self.dragging == f"{key} iso":
            self.preview_orbital(key, dragging)
        changed, opacity = imgui.slider_float("opacity", drawing.opacity, 0.05, 1.0)
        if changed:
            self.act(
                edits.set_orbital_style, key, preview=f"{key} opacity", opacity=round(opacity, 3)
            )
        help_marker("Opacity controls how much of objects behind the orbital remains visible.")
        if drawing.resolution is not None:
            current = min(RESOLUTIONS, key=lambda r: abs(r - drawing.resolution))
            changed, index = imgui.combo(
                "resolution", RESOLUTIONS.index(current), [str(r) for r in RESOLUTIONS]
            )
            imgui.set_item_tooltip("points along the longest side of the sampled box (DS: 48)")
            help_marker(
                "Samples along the longest box side; higher resolution gives finer surfaces."
            )
            if changed:
                self.act(edits.set_orbital_style, key, resolution=RESOLUTIONS[index])
        changed, smooth = imgui.checkbox("smooth shading", drawing.smooth)
        if changed:
            self.act(edits.set_orbital_style, key, smooth=smooth)
        colors = style.colors or ORBITAL_COLORS
        for index, label in enumerate(("+ lobe", "- lobe")):
            changed, color = imgui.color_edit3(label, list(colors[index]))
            if changed:
                new = list(colors)
                new[index] = tuple(round(c, 4) for c in color)
                self.act(edits.set_orbital_style, key, preview=f"{key} colours", colors=tuple(new))
        if imgui.button("Default look"):
            self.act(
                edits.set_orbital_style,
                key,
                isovalue=None,
                iso=None,
                colors=None,
                opacity=None,
                resolution=None,
                smooth=None,
            )

    def preview_orbital(self, key: str, dragging: bool) -> None:
        """Draw ``key`` at preview resolution while Z or isovalue is dragged; full
        resolution again once the slider lets go."""
        view = self.view
        if view is None:
            return
        wanted = {key} if dragging else view.orbital_preview - {key}
        if wanted != view.orbital_preview:
            view.orbital_preview = wanted
            self.shown = None  # rebuild even when the config is the same

    def delete_orbitals(self, keys) -> None:
        """Delete orbitals (and nothing else) in one undo step."""

        def remove(config, keys):
            for key in keys:
                config = edits.remove_orbital(config, key)
            return config

        self.act(remove, list(keys))
        self.orbital_selection = [k for k in self.orbital_selection if k not in keys]
