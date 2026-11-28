"""Original margin markings and separator exposures in a printed proof."""
import numpy as np
from scipy.ndimage import label

from .colour import luminance_from_frame
from .cover import share,summaries
from .spatial import image_points,read_polygon
from .values import InputError,integer,member,rounded,value_range


REGISTER_PURPOSES=("column_position","plate_spacing")


def register_purpose(params):
    return member(params.get("register_purpose","column_position"),REGISTER_PURPOSES,
                  "Saved margin register purpose")


def margin_dark(params):
    return value_range(params.get("ink_maximum",.18),"Maximum original margin ink light",.01,.90)


def original_margin_line(frame,params):
    h,w=frame.shape
    pts=image_points(params.get("points") or [[w*.12,h*.90],[w*.88,h*.90]],frame.shape,
                     "Printed margin original row",2,2)
    observed=np.clip(np.rint(pts).astype(int),[0,0],[w-1,h-1])
    if observed[0,1]!=observed[1,1]:
        raise InputError("Mark two locations on the same original paper margin row.")
    left,right=sorted(int(x) for x in observed[:,0])
    if right-left<3:
        raise InputError("Mark a line across at least four original paper pixels.")
    return int(observed[0,1]),left,right


def contiguous(indices):
    if not len(indices): return []
    groups=np.split(indices,np.flatnonzero(np.diff(indices)>1)+1)
    return [(int(each[0]),int(each[-1])) for each in groups]


def line_ink_pieces(frame,y,left,right,cutoff,minimum):
    """Re-run the exact ledger rule on one saved row: native dark runs at the saved width."""
    light,native=luminance_from_frame(frame)
    line=np.zeros(frame.shape,dtype=bool)
    line[y,left:right+1]=True
    measured=line&native
    ink=measured&(light<=cutoff)
    pieces=[]
    for start,end in contiguous(np.flatnonzero(ink[y])):
        if end-start+1>=minimum:
            pieces.append({"original_row":y,"source_start_column":start,"source_end_column":end,
                           "native_ink_pixels":end-start+1,"native_anchor_xy":[(start+end)//2,y]})
    return light,measured,ink,pieces


def margin_ledger(frame,params):
    y,left,right=original_margin_line(frame,params)
    cutoff=margin_dark(params)
    minimum=integer(params.get("minimum_mark_px",2),"Minimum printed mark width",1,1000)
    purpose=register_purpose(params)
    light,measured,ink,pieces=line_ink_pieces(frame,y,left,right,cutoff,minimum)
    line=np.zeros(frame.shape,dtype=bool)
    line[y,left:right+1]=True
    guide={"original_row":y,"source_columns":[left,right],"ink_maximum":cutoff,
           "minimum_mark_px":minimum,"register_purpose":purpose,"marks":pieces,
           "grid":list(frame.shape),"scale_mm":frame.metadata.mm_per_pixel}
    if len(pieces)!=2:
        usable=False
        reason=("The saved row must contain exactly two printed marks for register evidence; "
                f"{len(pieces)} meet the original ink threshold and minimum mark width.")
    elif purpose=="column_position":
        usable=True
        reason="Two marks are stored as original column position evidence, each bound to its own column."
    else:
        usable=True
        reason="Two marks are stored as plate spacing evidence; only their original column difference is binding."
    return {
        "title":"Margin register ledger","annotation":[[left,y],[right,y]],
        "statistics":{"measured_margin_pixels":int(measured.sum()),"dark_margin_pixels":int(ink.sum()),
                      "listed_marks":len(pieces),"original_coverage":share(measured.sum(),int(right-left+1)),
                      "register_purpose":purpose},
        "original_marks":pieces,"guidance":guide,
        "decision":{"usable":usable,"reason":reason},
        "legend":"Reports the printed marks actually measured across one original paper margin.",
    },{"main":np.where(measured,light,np.nan),"support":measured,"selection":ink,"uncertain":line&~measured}


def margin_profile(frame,params):
    y,left,right=original_margin_line(frame,params)
    light,native=luminance_from_frame(frame)
    measured=np.zeros(frame.shape,dtype=bool)
    measured[y,left:right+1]=native[y,left:right+1]
    ink=measured&(light<=margin_dark(params))
    columns=list(range(left,right+1))
    return {
        "title":"Original paper margin profile","annotation":[[left,y],[right,y]],
        "statistics":{"observed_original_margin_pixels":int(measured.sum()),"dark_original_margin_pixels":int(ink.sum())},
        "profile":{"original_column":columns,"luminance":[rounded(light[y,x],7) if native[y,x] else None for x in columns]},
        "legend":"Shows measured light directly along the original line through marks and paper.",
    },{"main":np.where(measured,light,np.nan),"support":measured,"selection":ink,"path":measured}


def mark_regions(frame,params):
    vertices,area=read_polygon(params.get("points"),frame.shape)
    light,native=luminance_from_frame(frame)
    measured=area&native
    ink=measured&(light<=margin_dark(params))
    groups,total=label(ink)
    size=integer(params.get("minimum_pixels",6),"Minimum printed mark area",1,22000)
    pieces=summaries(groups,light,frame.metadata.mm_per_pixel,size,70)
    kept=np.isin(groups,[item["patch"] for item in pieces])
    return {
        "title":"Observed printed registration marks","annotation":vertices.tolist(),
        "statistics":{"measured_paper_pixels":int(measured.sum()),"candidate_components":total,
                      "observed_mark_components":len(pieces),"retained_mark_pixels":int(kept.sum())},
        "marks":pieces,"legend":"Reports originally measured disconnected printed registration marks.",
    },{"main":np.where(measured,light,np.nan),"support":measured,"selection":kept}
