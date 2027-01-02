"""Lifts a figure off a plain white background. Needs numpy, scipy and rembg (isnet-anime).

White joined to the edge of the picture is background. White that is closed in, such as the gap
between an arm and a body, could also be a shirt, so a figure-finding model settles those.
"""
import threading
import numpy as np
from PIL import Image
from scipy import ndimage as nd

_session, _lock = None, threading.Lock()


def figure(im):
    """How sure the model is, from 0 to 1, that each pixel belongs to the figure."""
    global _session
    from rembg import new_session, remove
    with _lock:
        _session = _session or new_session("isnet-anime")
    return np.asarray(remove(im, session=_session, only_mask=True).convert("L"), float) / 255


def white_edges(im):
    a = np.asarray(im.convert("RGB")).min(axis=2)
    rim = np.concatenate([a[:3].ravel(), a[:, :3].ravel(), a[:, -3:].ravel()])
    return (rim >= 244).mean()


def lift(im, how=()):
    """The picture with a clear background, or None when the background is not plain white.
    `how` is the options of a line in bangumi.txt."""
    im = im.convert("RGB")
    if white_edges(im) < .4:
        return None
    rgb = np.asarray(im, float)
    low = rgb.min(axis=2)
    label, n = nd.label(low >= 241)
    edge = np.unique(np.concatenate([label[0], label[-1], label[:, 0], label[:, -1]]))
    back = np.isin(label, edge[edge > 0])
    sure = figure(im)
    sizes = np.bincount(label.ravel(), minlength=n + 1)
    means = nd.mean(sure, label, np.arange(n + 1))
    for i in range(1, n + 1):
        if sizes[i] > label.size * .00012 and i not in edge and means[i] < .4:
            back |= label == i
    lost = (back & (sure > .9)).sum() / max(1, (sure > .9).sum())
    if lost > .06 and how[:1] != ["plain"]:  # the white ran into white clothes: trust the model there
        back &= sure < .5
    if how[:1] == ["hole"]:
        back |= label == label[int(how[2]), int(how[1])]
    near = nd.binary_dilation(back, iterations=2) & ~back
    dark = nd.minimum_filter(np.where(back, 255, low), 5)
    alpha = np.where(back, 0., 1.)
    alpha[near] = np.clip((255 - low[near]) / np.maximum(255 - dark[near], 12), 0, 1)
    a = alpha[..., None]
    clean = np.where(a > .02, (rgb - (1 - a) * 255) / np.maximum(a, .02), 0).clip(0, 255)
    label, n = nd.label(alpha > .1)  # specks left by compression
    sizes = np.bincount(label.ravel(), minlength=n + 1)
    alpha[(sizes[label] < label.size * .00004) & (label > 0)] = 0
    out = Image.fromarray(np.dstack([clean, alpha * 255]).round().astype("uint8"), "RGBA")
    out.info["lost"] = round(float(lost), 3)
    return out.crop(out.getchannel("A").point(lambda v: 255 * (v > 20)).getbbox())
