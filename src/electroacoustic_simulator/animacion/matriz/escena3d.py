"""Escena 3D a escala real (PyVista/VTK): matriz o pistón, dos semiplanos de presión instantánea y la cúpula de
nivel a R = 3 m, con la zona brillante, la dirección pedida y, donde aplica, el lóbulo de rejilla predicho.

- Los planos y la cúpula no reciben luz: su color es el dato (tablas exactas CET-D9 y CET-L17 invertida).
- La cúpula se dibuja sin la mitad cercana a la cámara (sus normales apuntan hacia dentro, así que se descartan las
  caras traseras): se ve solo la mitad lejana, por dentro, como un corte, y no tapa los planos ni la matriz.
- Partes fijas de la matriz con materiales PBR y textura de entorno; conos con Phong, coloreados por su
  velocidad instantánea.
"""

from __future__ import annotations

import colorcet as cc
import numpy as np
import pyvista as pv
from acoustic_beamforming.steering import bright_cap, direction, hemisphere_points
from matplotlib.colors import ListedColormap, to_rgb

from ..arreglo.escena import MARCO_LADO, Altavoz
from .datos import CAMPO_LIM, DB_MAX, DB_MIN, rejilla_plano

T = dict(fondo="#f4f4f2", pantalla="#e4e4e1", tinta="#1d2024", tinta2="#555b63", tinta3="#8a9099",
         linea="#d9dbde", acento="#c77d00", tarjeta="#ffffff", gris="#cfd1d4", oscura="#6f7680")
CMAP_P = ListedColormap(cc.cm["CET_D9"](range(256)), name="CET_D9")
CMAP_DB = ListedColormap(cc.cm["CET_L17"](range(256))[::-1], name="CET_L17_r")
LUT_P = (np.asarray(CMAP_P(np.linspace(0, 1, 256)))[:, :3] * 255).astype(np.uint8)
LUT_DB = (np.asarray(CMAP_DB(np.linspace(0, 1, 256)))[:, :3] * 255).astype(np.uint8)
GRIS_CUPULA = np.array([226, 227, 224], np.uint8)
N_ESTELA = 36  # cuadros de estela (1,2 s a 30 fps)


def ease(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


def indice(Z, lim):
    """Índice de la tabla de 256 colores para Z en [lim0, lim1] (el test usa la misma regla para invertir)."""
    return np.clip(np.round((Z - lim[0]) / (lim[1] - lim[0]) * 255), 0, 255).astype(int)


def rgba_presion(Z):
    rgba = np.zeros(Z.shape + (4,), np.uint8)
    ok = np.isfinite(Z)
    rgba[ok, :3] = LUT_P[indice(Z[ok], (-CAMPO_LIM, CAMPO_LIM))]
    rgba[ok, 3] = 255
    return rgba


def rgba_plano(Z, A, alfa=1.0):
    """Colores del semiplano: presión en CET-D9; opacidad = borde suave A (0 fuera de la zona válida) × alfa."""
    rgba = rgba_presion(Z)
    rgba[..., 3] = np.round(255 * np.clip(A, 0, 1) * float(alfa)).astype(np.uint8) * np.isfinite(Z)
    return rgba


def rgb_nivel(db):
    return LUT_DB[indice(np.clip(db, DB_MIN, DB_MAX), (DB_MIN, DB_MAX))]


def _entorno():
    """Textura de entorno procedural (estudio claro con tres ventanas difusas) para la iluminación PBR."""
    H, W = 256, 512
    v = np.linspace(0, 1, H)[:, None]
    u = np.linspace(0, 1, W)[None, :]
    el, az = (0.5 - v) * np.pi, (u - 0.5) * 2 * np.pi

    def soft(a0, e0, w):
        return np.exp(-((((az - a0 + np.pi) % (2 * np.pi)) - np.pi) ** 2 + (el - e0) ** 2) / w ** 2)
    img = 0.55 + 0.35 * np.clip(np.sin(el), 0, 1) + 1.5 * soft(0.9, 0.6, 0.35) + 0.8 * soft(-1.7, 0.3, 0.45) \
        + 0.5 * soft(2.8, 0.8, 0.5)
    img = np.clip(img / img.max(), 0, 1)
    tex = pv.Texture((np.dstack([img * 0.99, img * 0.975, img * 0.955]) * 255).astype(np.uint8))
    tex.mipmap = True
    tex.interpolate = True
    return tex


def _pantalla(pos, ancho=0.95, alto=0.95):
    """Pantalla con huecos para los altavoces y un borde que se funde con el fondo (es infinita en el modelo)."""
    h = MARCO_LADO / 2
    xs, zs = np.unique(pos[:, 0]), np.unique(pos[:, 2])
    bx = np.sort(np.concatenate([np.linspace(-ancho / 2, ancho / 2, 261), xs - h, xs + h]))
    bz = np.sort(np.concatenate([np.linspace(-alto / 2, alto / 2, 261), zs - h, zs + h]))
    X, Z = np.meshgrid(bx, bz)
    g = pv.StructuredGrid(X, np.zeros_like(X), Z).extract_surface(algorithm="dataset_surface")
    cen = g.cell_centers().points
    hueco = np.zeros(g.n_cells, bool)
    for x0, _, z0 in pos:
        hueco |= (np.abs(cen[:, 0] - x0) < h) & (np.abs(cen[:, 2] - z0) < h)
    g = g.extract_cells(np.flatnonzero(~hueco)).extract_surface(algorithm="dataset_surface")
    p = g.points
    d = np.maximum(np.abs(p[:, 0]) / (ancho / 2), np.abs(p[:, 2]) / (alto / 2))
    t = ease((d - 0.8) / 0.2)
    c0, c1 = np.array(to_rgb(T["pantalla"])), np.array(to_rgb(T["fondo"]))
    g["rgb"] = (((1 - t)[:, None] * c0 + t[:, None] * c1) * 255).astype(np.uint8)
    return g


class Altavoces:
    """Un grupo de PC68-4 (geometría de la ficha técnica) con su pantalla; conos coloreables."""

    def __init__(self, pl, pos, radius):
        def mat(m, r):
            return dict(pbr=True, metallic=m, roughness=r, smooth_shading=True)
        self.actores = [pl.add_mesh(_pantalla(pos), scalars="rgb", rgb=True, lighting=False)]
        marcos, aros, sus, torn, mov, ids = [], [], [], [], [], []
        for i, (x0, _, z0) in enumerate(pos):
            a = Altavoz(x0, radius)
            for m in [a.aro, a.sus, a.cono, a.domo, a.marco, *a.tornillos]:
                m.translate((0, 0, z0), inplace=True)
            marcos.append(a.marco)
            aros.append(a.aro)
            sus.append(a.sus)
            torn += a.tornillos
            for m in (a.cono, a.domo):
                mov.append(m)
                ids.append(np.full(m.n_points, i))
        self.actores += [pl.add_mesh(pv.merge(marcos), color="#1b1c1f", **mat(0.0, 0.42)),
                         pl.add_mesh(pv.merge(aros), color="#232427", **mat(0.0, 0.75)),
                         pl.add_mesh(pv.merge(sus), color="#26272a", **mat(0.0, 0.7)),
                         pl.add_mesh(pv.merge(torn), color="#b9bdc3", **mat(1.0, 0.32))]
        self.conos = pv.merge(mov, merge_points=False)
        self.ids = np.concatenate(ids)
        self.conos["v"] = np.zeros(self.conos.n_points)
        self.actores.append(pl.add_mesh(self.conos, scalars="v", cmap=CMAP_P, clim=(-1, 1), show_scalar_bar=False,
                                        smooth_shading=True, ambient=0.55, diffuse=0.5, specular=0.12,
                                        specular_power=25))

    def visible(self, v: bool):
        for a in self.actores:
            a.SetVisibility(v)

    def velocidad(self, val):
        self.conos["v"] = val[self.ids]


def _anillo(u0, radio_deg, R, n=120):
    t1 = np.array([1.0, 0, 0]) if abs(u0[0]) < 0.9 else np.array([0, 0, 1.0])
    e1 = np.cross(u0, t1)
    e1 /= np.linalg.norm(e1)
    e2 = np.cross(u0, e1)
    a = np.deg2rad(radio_deg)
    tt = np.linspace(0, 2 * np.pi, n)
    return R * (np.cos(a) * u0 + np.sin(a) * (np.cos(tt)[:, None] * e1 + np.sin(tt)[:, None] * e2))


class Escena3D:
    def __init__(self, D, size):
        pv.global_theme.allow_empty_mesh = True
        self.D = D
        fis = D.fis
        self.R = R = D.R
        self.pl = pl = pv.Plotter(off_screen=True, window_size=size, lighting="none")
        pl.set_background(T["fondo"])
        pl.set_environment_texture(_entorno(), is_srgb=True)
        self.m64 = Altavoces(pl, D.pos, fis.radius)
        self.m1 = Altavoces(pl, np.zeros((1, 3)), fis.radius)
        # cúpula a R: mitad lejana vista por dentro
        u = fis.map_u
        self.cupula = pv.StructuredGrid(*(R * u[..., k] for k in range(3)))
        self.cupula["rgb"] = np.tile(GRIS_CUPULA, (self.cupula.n_points, 1))
        self.act_cupula = pl.add_mesh(self.cupula, scalars="rgb", rgb=True, lighting=False, culling="back")
        th = np.linspace(0, 2 * np.pi, 361)
        pl.add_mesh(pv.Spline(np.column_stack([R * np.cos(th), 0 * th, R * np.sin(th)]), 361), color=T["tinta3"],
                    line_width=1.2, lighting=False, opacity=0.6)
        # semiplanos (geometría fija en coordenadas del plano; se actualiza con u0)
        P = rejilla_plano(np.array([0, 1.0, 0]), np.array([1.0, 0, 0]), R)[2]
        self.planos, self.act_planos = [], []
        for _ in range(2):
            g = pv.StructuredGrid(P[..., 0], P[..., 1], P[..., 2])
            g["rgba"] = np.zeros((g.n_points, 4), np.uint8)
            self.planos.append(g)
            self.act_planos.append(pl.add_mesh(g, scalars="rgba", rgba=True, lighting=False))
        # zona brillante, rayo, diana, lóbulo de rejilla predicho y puntos de control
        self.anillo = pv.Spline(_anillo(np.array([0, 1.0, 0]), 5.0, R), 120)
        pl.add_mesh(self.anillo, color=T["acento"], line_width=4, lighting=False)
        self.rayo = pv.Line((0, 0, 0), (0, R, 0), resolution=1)
        pl.add_mesh(self.rayo, color=T["acento"], line_width=2.4, lighting=False)
        self.diana = pv.Sphere(radius=0.11, theta_resolution=32, phi_resolution=32)
        self.diana_base = self.diana.points.copy()
        pl.add_mesh(self.diana, color=T["acento"], smooth_shading=True, ambient=0.5, diffuse=0.6, specular=0.3)
        # estela de la dirección pedida sobre la cúpula (últimos cuadros), del ámbar al fondo
        self.estela = pv.PolyData(np.tile([0, R, 0.0], (N_ESTELA, 1)), lines=np.r_[N_ESTELA, np.arange(N_ESTELA)])
        self.estela["rgba"] = np.zeros((N_ESTELA, 4), np.uint8)
        self.act_estela = pl.add_mesh(self.estela, scalars="rgba", rgba=True, line_width=8, lighting=False)
        self.rejilla = pv.Line((0, 0, 0), (0, R, 0), resolution=40)
        self.act_rejilla = pl.add_mesh(self.rejilla, color=T["tinta"], line_width=2.0, lighting=False, opacity=0.8)
        b = D.cfg["brillante"]
        self._bright_cap = lambda u0: R * bright_cap(u0, float(b["radio_anillo_deg"]), int(b["n_anillo"]))
        self.ctrl_b = pv.PolyData(self._bright_cap(np.array([0, 1.0, 0])))
        self.act_ctrl_b = pl.add_mesh(self.ctrl_b, color=T["acento"], point_size=11, render_points_as_spheres=True)
        self.ctrl_u = hemisphere_points(int(D.cfg["oscura"]["n_puntos_hemisferio"]))
        self.ctrl_d = pv.PolyData(R * self.ctrl_u)
        self.act_ctrl_d = pl.add_mesh(self.ctrl_d, color=T["oscura"], point_size=5, render_points_as_spheres=True)
        for p_, col_, it in (((3, 6, 7), "#fff6ea", 0.6), ((-5, 5, 2), "#eef3ff", 0.4), ((0, -2, 6), "#ffffff", 0.25),
                             ((1, 7, -3), "#ffffff", 0.2)):
            pl.add_light(pv.Light(position=p_, focal_point=(0, 0.5, 0), color=col_, intensity=it,
                                  light_type="scene light"))
        pl.enable_depth_peeling(6)
        pl.enable_ssao(radius=0.05, bias=0.004, kernel_size=32, blur=True)
        pl.enable_anti_aliasing("ssaa")

    def actualizar(self, c, cam, vis):
        """c: campo de ``Fisica.campo`` (o None); cam: dict(cam, foco); vis: opciones de visibilidad."""
        D, R = self.D, self.R
        est = c["est"] if c is not None else None
        uno = est is not None and len(est.pos) == 1
        self.m64.visible(not uno)
        self.m1.visible(uno)
        if est is None:
            self.m64.velocidad(np.zeros(len(D.pos)))
            self.cupula["rgb"] = np.tile(GRIS_CUPULA, (self.cupula.n_points, 1))
            u0 = D.u_cap
        else:
            (self.m1 if uno else self.m64).velocidad(c["vel"])
            self.cupula["rgb"] = rgb_nivel(c["dbm"]).reshape(-1, 3, order="C")[self._orden_cupula()]
            u0 = est.u0
        for k in range(2):
            alfa = float(vis["planos"][k])
            on = c is not None and "planos" in c and alfa > 0
            self.act_planos[k].SetVisibility(on)
            if on:
                P, Z, A = c["planos"][k]
                g = self.planos[k]
                g.points = np.column_stack([P[..., j].ravel(order="F") for j in range(3)])
                g["rgba"] = rgba_plano(Z, A, alfa).reshape(-1, 4, order="F")
        self.anillo.points = _anillo(u0, float(D.cfg["evaluacion"]["brillante_deg"]), R)
        self.rayo.points = np.array([u0 * 0.05, u0 * R])
        self.diana.points = self.diana_base + u0 * R
        self.ctrl_b.points = self._bright_cap(u0)
        self.act_ctrl_b.SetVisibility(vis.get("control", False))
        self.act_ctrl_d.SetVisibility(vis.get("control", False))
        self.act_ctrl_d.GetProperty().SetOpacity(vis.get("control_alfa", 1.0))
        est_u = vis.get("estela")
        self.act_estela.SetVisibility(est_u is not None and len(est_u) > 1)
        if est_u is not None and len(est_u) > 1:
            u = np.asarray(est_u, float)[-N_ESTELA:]
            pts = np.vstack([np.tile(u[0], (N_ESTELA - len(u), 1)), u]) * R * 0.995
            self.estela.points = pts
            a = np.linspace(0, 1, N_ESTELA) ** 1.5
            a[: N_ESTELA - len(u)] = 0
            col = np.array(to_rgb(T["acento"])) * 255
            self.estela["rgba"] = np.column_stack([np.tile(col, (N_ESTELA, 1)), 230 * a]).astype(np.uint8)
        rj = vis.get("rejilla")
        self.act_rejilla.SetVisibility(rj is not None)
        if rj is not None:
            ur = direction(rj, 0.0)
            self.rejilla.points = np.linspace(ur * 0.05, ur * R, 41)
        cm = self.pl.camera
        cm.position, cm.focal_point, cm.up, cm.view_angle = tuple(cam["cam"]), tuple(cam["foco"]), (0, 0, 1), cam["va"]

    def _orden_cupula(self):
        """Índices que llevan la rejilla [n_e, n_phi] (orden C) al orden de puntos del StructuredGrid (orden F)."""
        if not hasattr(self, "_oc"):
            ne, nphi = self.D.fis.map_u.shape[:2]
            self._oc = np.arange(ne * nphi).reshape(ne, nphi).ravel(order="F")
        return self._oc

    def render(self, c, cam, vis):
        self.actualizar(c, cam, vis)
        self.pl.renderer.ResetCameraClippingRange()
        self.pl.render()
        return self.pl.screenshot(return_img=True)
