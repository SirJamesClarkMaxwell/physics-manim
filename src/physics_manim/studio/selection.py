"""Defect-Studio's inverted hull, confined to the editor viewport."""

import numpy as np
from manimlib import Group, Surface

SELECTION_RGB = (0.91, 0.52, 0.02)


def shell(body: Surface, centre=None) -> Surface:
    """Share vertices and indices; convex flat faces may need outward winding."""
    result = Surface(resolution=(2, 2))
    result.data = body.data
    result.triangle_indices = body.triangle_indices
    result.uniforms["stroke_radius"] = getattr(body, "selection_stroke_radius", 0.0)
    result.uniforms["outline_width"] = 3.0
    result.uniforms["studio_orthographic"] = 0.0
    result.replace_shader_code(
        "uniform float is_fixed_in_frame;",
        "uniform float studio_orthographic;\nuniform float is_fixed_in_frame;",
    )
    if centre is not None:
        normal = body.get_unit_normals()
        if np.mean(np.sum(normal * (body.get_points() - centre), axis=1)) < 0:
            result.data = body.data.copy()
            result.data["du_point"], result.data["dv_point"] = (
                body.data["dv_point"],
                body.data["du_point"],
            )
            result.triangle_indices = body.triangle_indices.reshape(-1, 3)[:, ::-1].ravel()
    result.replace_shader_code(
        "const float EPSILON",
        "uniform float pixel_size;\nuniform float outline_width;\nuniform float stroke_radius;\nuniform float frame_scale;\nconst float EPSILON",
    )
    result.replace_shader_code(
        r"v_color = finalize_color\(rgba, point, unit_normal\);",
        """
        // Match zoom-independent line strokes; surface bodies leave stroke_radius at zero.
        vec3 shell_point = point + unit_normal * stroke_radius * (frame_scale - 1.0);
        emit_gl_Position(shell_point);
        vec3 direction = mix(normalize(camera_position - shell_point), normalize(vec3(view[0][2], view[1][2], view[2][2])), studio_orthographic);
        vec3 rim_normal = unit_normal - direction * dot(unit_normal, direction);
        float offset = outline_width * pixel_size * gl_Position.w;
        emit_gl_Position(shell_point + rim_normal * offset);
        // Keep rgba active: ManimGL binds every attribute of the body's vertex format.
        v_color = vec4(0.91, 0.52, 0.02, step(0.0, rgba.a));
        """,
    )
    result.replace_shader_code(r"void main\(\) \{", "void main() { if (gl_FrontFacing) discard;")
    return result


class SelectionShells(Group):
    """A separate capture pass: depth-tested, without writing depth behind translucent bodies."""

    def render(self, ctx, camera_uniforms):
        fbo = ctx.fbo
        before = fbo.depth_mask
        try:
            fbo.depth_mask = False
            super().render(ctx, camera_uniforms)
        finally:
            fbo.depth_mask = before
