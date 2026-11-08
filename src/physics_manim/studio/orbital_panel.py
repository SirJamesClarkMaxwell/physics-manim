"""Orbital panel and style editor for Physics Studio."""

from __future__ import annotations

import numpy as np
from imgui_bundle import imgui

from physics_manim.core.config import HYBRIDS
from physics_manim.studio import document as edits


class OrbitalPanelMixin:
    def orbitals(self) -> None:
        """Orbital records (SPEC D17): atomic orbitals, hybrids, bond pairs and combinations."""
        if self.document is None:
            return
        config = self.document.config
        structure = self.model()[0]
        chosen = [i for i in self.ordered_selection() if not structure.site(i).is_vacancy]
        host = chosen[0] if chosen else None
        imgui.separator_text("Add on the selected atom")
        n, l, m = self.new_orbital
        imgui.set_next_item_width(140)
        changed, values = imgui.input_int3("n l m", [n, l, m])
        if changed:
            n = max(1, values[0])
            l = int(np.clip(values[1], 0, n - 1))
            self.new_orbital = (n, l, int(np.clip(values[2], -l, l)))
        imgui.same_line()
        imgui.set_next_item_width(70)
        _, self.new_z = imgui.input_float("Z", self.new_z, 0, 0, "%.3f")
        imgui.set_item_tooltip("0: Z_eff of the element (Clementi-Raimondi); other shells need Z.")
        imgui.same_line()
        imgui.begin_disabled(host is None)
        if imgui.button("Add orbital"):
            self.act(edits.add_hydrogenic, host, *self.new_orbital, self.new_z or None)
        imgui.end_disabled()
        shell, kind = self.new_hybrid
        imgui.set_next_item_width(60)
        changed, shell = imgui.input_int("n##hybrid", shell, 0)
        imgui.same_line()
        imgui.set_next_item_width(70)
        picked, kind = imgui.combo("##kind", kind, list(HYBRIDS))
        if changed or picked:
            self.new_hybrid = (max(1, shell), kind)
        imgui.same_line()
        pair = self.ordered_selection()
        target = pair[1] if len(pair) == 2 and host == pair[0] else None
        imgui.begin_disabled(target is None)
        if imgui.button("Add hybrid toward"):
            n, kind = self.new_hybrid
            self.act(edits.add_hybrid, host, n, HYBRIDS[kind], target)
        imgui.end_disabled()
        imgui.set_item_tooltip(
            "Select the atom, then the site it points at (an atom or a vacancy)."
        )
        frames = [None, *(a.name for a in config.axes)]
        if self.new_hybrid_axes not in frames:
            self.new_hybrid_axes = None
        imgui.same_line()
        imgui.begin_disabled(len(pair) != 1 or host is None)
        if imgui.button("Add set"):
            n, kind = self.new_hybrid
            self.act(edits.add_hybrid_set, host, n, HYBRIDS[kind], self.new_hybrid_axes)
        imgui.end_disabled()
        imgui.set_next_item_width(160)
        changed, index = imgui.combo(
            "axes##hybrid", frames.index(self.new_hybrid_axes), ["global", *frames[1:]]
        )
        if changed:
            self.new_hybrid_axes = frames[index]
        imgui.separator_text("Add bond pair")
        imgui.text("Uses n l m and Z above")
        imgui.same_line()
        imgui.begin_disabled(len(pair) != 2 or len(chosen) != 2)
        if imgui.button("Add bond pair"):
            self.act(edits.add_bond_pair, pair[0], pair[1], *self.new_orbital, self.new_z or None)
        imgui.end_disabled()
        imgui.set_item_tooltip(
            "Select two atoms in order: first = site, second = partner. "
            "m is in the bond frame (z along the bond). Adds bonding and antibonding orbitals."
        )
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
        if len(picked) == 1:
            self.orbital_editor(picked[0], sheet.orbital(picked[0]))

    def orbital_editor(self, key: str, style) -> None:
        from physics_manim.gl.structure import ORBITAL_COLORS, ORBITAL_LEVEL

        imgui.push_id(f"orbital:{key}")
        imgui.separator_text(key)
        level = style.isovalue or ORBITAL_LEVEL
        changed, level = imgui.drag_float("isovalue", level, 0.002, 0.005, 2.0, "%.3f")
        imgui.set_item_tooltip("|psi| where the lobes are drawn, Å^-3/2")
        if changed:
            self.act(
                edits.set_orbital_style, key, preview=f"{key} isovalue", isovalue=round(level, 4)
            )
        colors = style.colors or ORBITAL_COLORS
        for index, label in enumerate(("+ lobe", "- lobe")):
            changed, color = imgui.color_edit3(label, list(colors[index]))
            if changed:
                new = list(colors)
                new[index] = tuple(round(c, 4) for c in color)
                self.act(edits.set_orbital_style, key, preview=f"{key} colours", colors=tuple(new))
        if imgui.button("Default look"):
            self.act(edits.set_orbital_style, key, isovalue=None, colors=None)
        imgui.same_line()
        if imgui.button("Delete orbital"):
            self.act(edits.remove_orbital, key)
        imgui.pop_id()
