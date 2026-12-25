"""LibreQuake's marine wears ribbed sleeves and steel shoulder plates; the arena model came with bare arms and leather
plates, which read as Quake III's Ranger.  This repaints those parts of a body skin, found by the rig: the triangles
that move with the upper arm and forearm are sleeve, those that move with a pauldron are plate."""
import random
import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter

CLOTH = {'default': (114, 50, 36), 'red': (138, 28, 18), 'blue': (24, 50, 130)}


def mask(body, size, bones):
    out = Image.new('L', size)
    draw = ImageDraw.Draw(out)
    for s in body.parts['upper'][1]:
        uv = np.frombuffer(s['uv'], '<f4').reshape(-1, 2) * size
        owner = body.bone_of['upper', s['name']]
        for t in np.frombuffer(s['tris'], '<i4').reshape(-1, 3):
            if sum(owner[v].split('.')[0] in bones for v in t) >= 2:
                draw.polygon([tuple(uv[v]) for v in t], fill=255, outline=255)
    return out.filter(ImageFilter.MaxFilter(5))                  # a margin, so no skin shows at the seams


def cloth(size, colour):
    """ribbed fabric: a rounded fold every few pixels round the arm, with grain"""
    w, h = size
    rng = np.random.default_rng(11)
    x = np.arange(w)
    fold = .72 + .34 * np.abs(np.sin(x * np.pi / 17.0)) ** .6
    grain = Image.fromarray(rng.integers(0, 256, (h // 3, w // 3), np.uint8)).resize(size, Image.BICUBIC)
    shade = fold[None, :] * (.86 + np.asarray(grain, float) / 255 * .28)
    return np.clip(np.array(colour, float)[None, None, :] * shade[..., None], 0, 255)


def gauntlets(a, body):
    """long brown leather gloves over the forearms, as LibreQuake's marine wears: a rolled cuff at the top and a black
    ribbed strip down the outside"""
    h, w = a.shape[:2]
    rng = np.random.default_rng(23)
    grain = np.asarray(Image.fromarray(rng.integers(0, 256, (h // 3, w // 3), np.uint8)).resize((w, h), Image.BICUBIC), float) / 255
    out = a.copy()
    origin = body.origin['upper']
    for s in body.parts['upper'][1]:
        uv = np.frombuffer(s['uv'], '<f4').reshape(-1, 2) * (w, h)
        owner = body.bone_of['upper', s['name']]
        pos = s['pos'] + origin
        for t in np.frombuffer(s['tris'], '<i4').reshape(-1, 3):
            if sum(owner[v].split('.')[0] in ('arm', 'forearm') for v in t) < 2:
                continue
            side = next(owner[v] for v in t if '.' in owner[v]).split('.')[-1]
            elbow, hand = body.bones['forearm.' + side], body.bones['hand.' + side]
            axis = hand - elbow
            (x0, y0), (x1, y1), (x2, y2) = uv[t]
            area = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
            if abs(area) < 1e-6:
                continue
            gx, gy = np.meshgrid(np.arange(max(0, int(uv[t, 0].min()) - 1), min(w, int(uv[t, 0].max()) + 2)),
                                 np.arange(max(0, int(uv[t, 1].min()) - 1), min(h, int(uv[t, 1].max()) + 2)))
            b1 = ((gx + .5 - x0) * (y2 - y0) - (x2 - x0) * (gy + .5 - y0)) / area
            b2 = ((x1 - x0) * (gy + .5 - y0) - (gx + .5 - x0) * (y1 - y0)) / area
            b0 = 1 - b1 - b2
            inside = (b0 > -.06) & (b1 > -.06) & (b2 > -.06)
            point = b0[..., None] * pos[t[0]] + b1[..., None] * pos[t[1]] + b2[..., None] * pos[t[2]]
            along = (point - elbow) @ axis / (axis @ axis)          # 0 at the elbow, 1 at the wrist
            on = inside & (along > -.12)
            if not on.any():
                continue
            shade = .82 + .36 * grain[gy, gx]
            colour = np.array([86, 60, 42], float) * shade[..., None]
            cuff = along < .06
            colour[cuff] = np.array([120, 88, 60], float) * shade[cuff][..., None]
            colour[(along > .06) & (along < .13)] = (34, 24, 18)
            outward = point - elbow - along[..., None] * axis
            outer = (outward[..., 1] * (1 if elbow[1] > 0 else -1) > .9) & (along > .2) & (along < .86)
            colour[outer] = (18, 16, 16)
            colour[outer & ((along * 11) % 1 < .42)] = (70, 66, 62)
            out[gy[on], gx[on]] = colour[on]
    return np.clip(out, 0, 255)


def boots(a, body, unchanged):
    """darker brown, with the black ribbed strip down the front.  unchanged: pixels alike in every team's skin, which
    tells the leather from the trousers tucked into it"""
    h, w = a.shape[:2]
    leather = np.zeros((h, w), bool); strip = np.zeros((h, w), float)
    for s in body.parts['lower'][1]:
        uv = np.frombuffer(s['uv'], '<f4').reshape(-1, 2) * (w, h)
        owner = body.bone_of['lower', s['name']]
        pos = s['pos']
        feet = {side: pos[[i for i, o in enumerate(owner) if o == 'foot.' + side]] for side in 'LR'}
        for t in np.frombuffer(s['tris'], '<i4').reshape(-1, 3):
            if sum(owner[v].split('.')[0] in ('shin', 'foot') for v in t) < 2:
                continue
            side = owner[t[0]].split('.')[-1]
            (x0, y0), (x1, y1), (x2, y2) = uv[t]
            area = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
            if abs(area) < 1e-6:
                continue
            gx, gy = np.meshgrid(np.arange(max(0, int(uv[t, 0].min()) - 1), min(w, int(uv[t, 0].max()) + 2)),
                                 np.arange(max(0, int(uv[t, 1].min()) - 1), min(h, int(uv[t, 1].max()) + 2)))
            b1 = ((gx + .5 - x0) * (y2 - y0) - (x2 - x0) * (gy + .5 - y0)) / area
            b2 = ((x1 - x0) * (gy + .5 - y0) - (gx + .5 - x0) * (y1 - y0)) / area
            b0 = 1 - b1 - b2
            inside = (b0 > -.06) & (b1 > -.06) & (b2 > -.06)
            leather[gy[inside], gx[inside]] = True
            normal = s['normal'][t].mean(0)
            if normal[0] > .45 and len(feet[side]):                   # faces forward
                point = b0[..., None] * pos[t[0]] + b1[..., None] * pos[t[1]] + b2[..., None] * pos[t[2]]
                mid = feet[side][:, 1].mean()
                band = np.clip((1.45 - np.abs(point[..., 1] - mid)) * 3, 0, 1) * (point[..., 2] > feet[side][:, 2].max() + .2)
                rib = np.where((point[..., 2] % 1.15) < .5, .55, 1.0)
                strip[gy[inside], gx[inside]] = (band * rib + band * .001)[inside]
    leather &= unchanged
    lum = a @ np.array([.3, .59, .11])
    brown = np.clip(lum[..., None] / 118, 0, 1.5) * np.array([92, 66, 46], float)
    a = np.where(leather[..., None], brown, a)
    black = np.clip(strip * 1.0, 0, 1)
    on = leather & (strip > 0)
    ribbed = np.array([14, 13, 13], float) + black[..., None] * np.array([52, 50, 48], float)
    return np.where(on[..., None], ribbed, a)


def paint(image, body, skin, teams):
    a = np.asarray(image.convert('RGB'), float)
    arms = mask(body, image.size, ('arm', 'forearm'))
    m = np.asarray(arms, float)[..., None] / 255
    # keep a little of the old light and shade, not the muscle lines
    soft = np.asarray(image.convert('L').filter(ImageFilter.GaussianBlur(9)), float)
    level = soft / max(1.0, soft[m[..., 0] > 0].mean()) if m.any() else soft
    fabric = cloth(image.size, CLOTH[skin]) * np.clip(.45 + .45 * level, .55, 1.0)[..., None]
    a = a * (1 - m) + np.clip(fabric, 0, 255) * m
    if skin == 'default':                                        # the team skins keep their coloured plates
        p = np.asarray(ImageChops.subtract(mask(body, image.size, ('pauldron',)), arms), float)[..., None] / 255
        lum = a @ np.array([.3, .59, .11])
        steel = np.clip((lum[..., None] - 60) * 1.12 + 78, 0, 255) * np.array([.96, .98, 1.02])
        a = a * (1 - p) + np.clip(steel, 0, 255) * p
    differ = np.zeros(a.shape[:2])
    plain = [np.asarray(t.convert('RGB'), float) for t in teams]
    for other in plain[1:]:
        differ = np.maximum(differ, np.abs(other - plain[0]).sum(2))
    a = gauntlets(a, body)
    a = boots(a, body, differ < 24)
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
