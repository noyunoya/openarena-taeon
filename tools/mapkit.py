"""brush and entity writers shared by the map generators"""
CAULK = "common/caulk"
out = []
ent_count = 0


def box(a, b, c, d, e, f, tex_all=CAULK, tex=None):
    """axis-aligned brush. tex: dict face->texture, faces: x0 x1 y0 y1 z0 z1"""
    tex = tex or {}
    t = lambda k: tex.get(k, tex_all)
    faces = [
        # (p1, p2, p3) wound so that (p3-p1)x(p2-p1) points outward
        (((d, e, c), (a, e, c), (a, b, c)), t("z0")),
        (((a, b, f), (a, e, f), (d, e, f)), t("z1")),
        (((a, b, f), (d, b, f), (d, b, c)), t("y0")),
        (((d, e, f), (d, b, f), (d, b, c)), t("x1")),   # fixed below by check
        (((a, e, f), (d, e, f), (d, e, c)), t("y1")),
        (((a, b, f), (a, b, c), (a, e, c)), t("x0")),
    ]
    normals = [(0, 0, -1), (0, 0, 1), (0, -1, 0), (1, 0, 0), (0, 1, 0), (-1, 0, 0)]
    s = "{\n"
    for ((p1, p2, p3), tx), n in zip(faces, normals):
        u = tuple(p3[i] - p1[i] for i in range(3))
        v = tuple(p2[i] - p1[i] for i in range(3))
        cr = (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])
        if sum(cr[i] * n[i] for i in range(3)) < 0:
            p2, p3 = p3, p2
        pt = lambda p: "( %d %d %d )" % p
        s += "%s %s %s %s 0 0 0 0.5 0.5 0 0 0\n" % (pt(p1), pt(p2), pt(p3), tx)
    return s + "}\n"


def entity(props, brushes=""):
    global ent_count
    s = "// entity %d\n{\n" % ent_count
    ent_count += 1
    for k, v in props:
        s += '"%s" "%s"\n' % (k, v)
    s += brushes + "}\n"
    out.append(s)


def pt(cls, x, y, z, **kw):
    props = [("classname", cls), ("origin", "%d %d %d" % (x, y, z))]
    props += list(kw.items())
    entity(props)
