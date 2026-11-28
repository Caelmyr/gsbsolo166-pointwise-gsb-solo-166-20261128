"""Procedural contact prints with original frame and witness marks."""
from datetime import datetime,timedelta,timezone

import numpy as np

from .frame import Frame,Scene

TRAINING_SOURCE="photostrip-p5-native-proof-v1"
TRAINING_LABEL="P-5 · Synthetic photo contact strip"
WIDTH,HEIGHT=466,288
PANELS=((49,170),(181,277),(291,413))


def composite(index):
    y,x=np.indices((HEIGHT,WIDTH))
    light=np.zeros((HEIGHT,WIDTH),dtype=float)+188.
    paper=(x>=26)&(x<=438)&(y>=23)&(y<=263)
    light[paper]=231
    for k,(left,right) in enumerate(PANELS):
        remit=(x>=left)&(x<=right)&(y>=61)&(y<=207)
        bounds=remit&((x<left+3)|(x>right-3)|(y<64)|(y>204))
        sky=y*.51
        distance=(x-left)/(right-left)
        side=(117 + (92-sky)*.72 + 9*np.sin(x*.080)-2.4*k)
        light[remit]=side[remit]
        hills=remit&(y>=127+19*np.sin(distance*4.8+k)+10*np.cos(distance*8.2+k))
        light[hills]=83.+19*np.sin(x[hills]*.09)+7*np.cos(y[hills]*.16)
        subject=remit&(((x-(left+(right-left)*(.56+.05*k)))/12)**2+((y-(143-.9*k))/24)**2<=1)
        light[subject]=46.+15*np.cos(y[subject]*.094)
        light[bounds]=67
        strip=(x>=left+7)&(x<=right-9)&(y>=219)&(y<=242)
        for s, width in [(0,3),(7,5),(15,2),(22,4),(31,3),(38,5)]:
            tick=strip&(x>=left+8+s)&(x<=left+8+s+width)
            light[tick]=57+(k*8 if s%2 else 0)
    for a,b in [(50,56),(175,182),(283,291),(414,422)]:
        light[(x>=a)&(x<=b)&(y>=249)&(y<=254)]=58
    light+=np.random.default_rng(714+index).normal(0,.92,size=y.shape)
    if index==3:
        light+=np.where((x>300)&(y<200),3.8,0)
    channels=np.stack([light*1.015,light,light*.963],axis=-1)
    return np.rint(np.clip(channels,0,255)).astype(np.uint8)


def survey_frames():
    t=datetime(2026,11,28,6,25,tzinfo=timezone.utc)
    labels=("P-5 · Original contact sheet","P-5 · Same-grid proof repeat",
            "P-5 · Paper reference","P-5 · Alternate proof repeat")
    frames=[]
    for index,name in enumerate(labels):
        native=np.ones((HEIGHT,WIDTH),dtype=bool)
        if index in (1,3):
            native[222:227,303:308]=False
        meta=Scene.read({
            "name":name,"captured_at":(t+timedelta(minutes=7*index)).isoformat(),
            "orientation":"upright","light_mode":"reflected","instrument":"Synthetic contact proof scanner",
            "specimen_kind":"contact-proof" if index==0 else "proof-repeat","specimen_part":"paper-window",
            "mm_per_pixel":.16,"notes":"Procedural grey contact-print images with original source marks.",
        },synthetic=True)
        frames.append(Frame(composite(index),native,meta))
    return frames
