"""Reopen actual crop regions and margin registrations on aligned paper photos."""
import numpy as np
from scipy.ndimage import binary_erosion

from .colour import luminance_from_frame,rgb_lab
from .cover import share
from .margins import REGISTER_PURPOSES, margin_dark,original_margin_line,line_ink_pieces
from .spatial import read_polygon
from .strip import box_mask,fixed_bounds
from .values import InputError,integer,mapping,rounded,sequence,value_range


def stored_geometry(frame,raw):
    guide=mapping(raw,"Saved original paper geometry")
    scale=value_range(guide.get("scale_mm"),"Saved paper spacing",.001,10)
    if guide.get("grid")!=list(frame.shape) or abs(scale/frame.metadata.mm_per_pixel-1)>.005:
        raise InputError("Use an already aligned sheet scan at the saved original detector spacing.")
    return guide


def proof_repeat(frame,params):
    raw=params.get("proof_finding")
    if raw is None:
        polygon,region=read_polygon(params.get("points"),frame.shape)
        vertices=polygon.tolist()
    else:
        guide=stored_geometry(frame,raw)
        bounds=fixed_bounds(guide.get("bounds_xyxy"),frame.shape,"Saved paper bounds")
        vertices,region=box_mask(bounds,frame.shape)
    light,native=luminance_from_frame(frame)
    measured=region&native
    return {
        "title":"Contact proof repeat","annotation":vertices,
        "statistics":{"expected_paper_pixels":int(region.sum()),"measured_paper_pixels":int(measured.sum()),
                      "original_paper_coverage":share(measured.sum(),region.sum()),
                      "mean_original_paper_light":rounded(light[measured].mean(),6) if measured.any() else None},
        "legend":"Reviews measured detector support in the actual saved physical paper window.",
    },{"main":np.where(measured,light,np.nan),"support":measured,"selection":measured,"uncertain":region&~native}


def _saved_margin_guide(frame,raw):
    guide=stored_geometry(frame,raw)
    h,w=frame.shape
    start,end=sequence(guide.get("source_columns"),"Saved margin row endpoints",2,2)
    left=integer(start,"First original margin column",0,w-1)
    right=integer(end,"Last original margin column",left,w-1)
    y=integer(guide.get("original_row"),"Saved original margin row",0,h-1)
    limit=margin_dark(guide)
    minimum=integer(guide.get("minimum_mark_px",2),"Saved minimum printed mark width",1,1000)
    purpose=guide.get("register_purpose","column_position")
    if purpose not in REGISTER_PURPOSES:
        raise InputError("The saved margin register purpose is not recognised.")
    archived=sequence(guide.get("marks"),"Saved original margin marks",0,w)
    return left,right,y,limit,minimum,purpose,archived


def _register_decision(purpose,archived,measured):
    if len(archived)!=2 or len(measured)!=2:
        return {"usable":False,
                "reason":"Missing evidence: the old method cannot present exactly two measured original marks."}
    old_centres=[int(mark["native_anchor_xy"][0]) for mark in archived]
    new_centres=[int(mark["native_anchor_xy"][0]) for mark in measured]
    shifts=[new-old for old,new in zip(old_centres,new_centres,strict=True)]
    if purpose=="column_position":
        holds=[new==old for old,new in zip(old_centres,new_centres,strict=True)]
        reason=("Both measured centres remain on their own original columns." if all(holds) else
                "Column position evidence fails: a measured centre left its own original column; "
                "a common translation is not original column alignment.")
        return {"usable":all(holds),"purpose":purpose,"old_anchor_columns":old_centres,
                "measured_anchor_columns":new_centres,"column_shifts":shifts,"checks":holds,"reason":reason}
    old_gap=old_centres[1]-old_centres[0]
    new_gap=new_centres[1]-new_centres[0]
    gap_holds=new_gap==old_gap
    reason=("The original column difference between the two centres matches the first photograph; "
            "common displacement is tolerated but does not establish original column alignment."
            if gap_holds else
            "Plate spacing evidence fails: the original column difference between the two centres "
            "no longer matches the first photograph.")
    return {"usable":gap_holds,"purpose":purpose,"old_anchor_columns":old_centres,
            "measured_anchor_columns":new_centres,"column_shifts":shifts,
            "old_column_difference":old_gap,"measured_column_difference":new_gap,
            "checks":[gap_holds],"reason":reason}


def margin_repeat(frame,params):
    if params.get("margin_finding") is None:
        y,left,right=original_margin_line(frame,params)
        limit=margin_dark(params)
        minimum=integer(params.get("minimum_mark_px",2),"Minimum printed mark width",1,1000)
        purpose=None
        archived=[]
    else:
        left,right,y,limit,minimum,purpose,archived=_saved_margin_guide(frame,params["margin_finding"])
    light,observed,ink,pieces=line_ink_pieces(frame,y,left,right,limit,minimum)
    line=np.zeros(frame.shape,dtype=bool)
    line[y,left:right+1]=True
    rows=[]
    for old in archived:
        record=mapping(old,"Archived printed mark")
        a=integer(record.get("source_start_column"),"First column of original mark",left,right)
        b=integer(record.get("source_end_column"),"Last column of original mark",a,right)
        rows.append({"original_row":y,"original_start":a,"original_end":b,
                     "observed_pixels":int(observed[y,a:b+1].sum()),"dark_pixels":int(ink[y,a:b+1].sum())})
    measured_marks=[{"original_row":y,"original_start":mark["source_start_column"],
                     "original_end":mark["source_end_column"],"native_ink_pixels":mark["native_ink_pixels"],
                     "anchor_column":mark["native_anchor_xy"][0]} for mark in pieces]
    statistics={"expected_original_margin_pixels":int(line.sum()),"observed_original_margin_pixels":int(observed.sum()),
                "dark_original_margin_pixels":int(ink.sum()),"original_margin_coverage":share(observed.sum(),line.sum()),
                "measured_mark_count":len(pieces)}
    report={
        "title":"Margin register repeat","annotation":[[left,y],[right,y]],
        "statistics":statistics,
        "original_marks":rows,"measured_marks":measured_marks,
        "legend":"Reopens actual saved paper margin evidence and reads its original printed marks.",
    }
    if purpose is not None:
        decision=_register_decision(purpose,archived,pieces)
        report["decision"]=decision
        statistics["register_purpose"]=purpose
        statistics["register_check_passed"]=decision["usable"]
    return report,{"main":np.where(observed,light,np.nan),"support":observed,"selection":ink,"uncertain":line&~observed}


def proof_cells(frame,params):
    points,area=read_polygon(params.get("points"),frame.shape)
    light,native=luminance_from_frame(frame)
    observed=area&native
    cell=integer(params.get("cell_px",16),"Original sheet grid cell width",3,100)
    rows=[]
    for y in range(0,frame.shape[0],cell):
        for x in range(0,frame.shape[1],cell):
            box=np.s_[y:y+cell,x:x+cell]
            values=light[box][observed[box]]
            if len(values):
                rows.append({"original_left":x,"original_top":y,"native_pixels":len(values),
                             "mean_original_light":rounded(values.mean(),6),
                             "p10_original_light":rounded(np.quantile(values,.10),6)})
    return {
        "title":"Fixed original paper density grid","annotation":points.tolist(),
        "statistics":{"grid_cells":len(rows),"native_window_pixels":int(observed.sum())},
        "cells":rows,"legend":"Reports original paper light distribution in a fixed detector grid.",
    },{"main":np.where(observed,light,np.nan),"support":observed,"selection":observed}


def proof_density(frame,params):
    points,region=read_polygon(params.get("points"),frame.shape)
    light,native=luminance_from_frame(frame)
    observed=region&native
    solid=observed&(light<=margin_dark(params))
    paper=light[observed]
    return {
        "title":"Observed photographic density","annotation":points.tolist(),
        "statistics":{"area_expected_pixels":int(region.sum()),"area_observed_pixels":len(paper),
                      "native_dark_pixels":int(solid.sum()),"observed_dark_fraction":share(solid.sum(),len(paper)),
                      "median_original_light":rounded(np.median(paper),6) if len(paper) else None},
        "legend":"Measures apparent image density in the chosen original print region.",
    },{"main":np.where(observed,light,np.nan),"support":observed,"selection":solid}


def blank_paper(frame,params):
    vertices,area=read_polygon(params.get("points"),frame.shape)
    light,native=luminance_from_frame(frame)
    lab=rgb_lab(frame.rgb)
    observed=area&native
    minimum=value_range(params.get("white_minimum",.61),"Minimum clear paper light",.03,.98)
    paper=observed&(light>=minimum)
    values=lab[paper]
    return {
        "title":"Blank original paper reference","annotation":vertices.tolist(),
        "statistics":{"original_pixels":int(observed.sum()),"bright_reference_pixels":len(values),
                      "mean_reference_L":rounded(values[:,0].mean(),6) if len(values) else None,
                      "mean_reference_b":rounded(values[:,2].mean(),6) if len(values) else None},
        "legend":"Reads paper-colour reference from truly observed bright original pixels.",
    },{"main":np.where(observed,light,np.nan),"support":observed,"selection":paper}


def paper_rim(frame,params):
    vertices,area=read_polygon(params.get("points"),frame.shape)
    radius=integer(params.get("rim_px",3),"Edge strip width",1,20)
    strip=area&~binary_erosion(area,iterations=radius)
    light,native=luminance_from_frame(frame)
    measured=strip&native
    ink=measured&(light<=margin_dark(params))
    lines=[{"row":int(y),"expected":int(strip[y].sum()),"original":int(measured[y].sum()),"dark":int(ink[y].sum())}
           for y in np.flatnonzero(strip.any(axis=1))]
    return {
        "title":"Original trim-edge shade","annotation":vertices.tolist(),
        "statistics":{"edge_expected_pixels":int(strip.sum()),"edge_measured_pixels":int(measured.sum()),
                      "edge_ink_pixels":int(ink.sum())},
        "rows":lines,"legend":"Reports original dark paper-rim measurements and actual detector coverage.",
    },{"main":np.where(measured,light,np.nan),"support":measured,"selection":ink,"uncertain":strip&~native}


def aligned_paper_delta(first,second,params):
    if second.shape!=first.shape or abs(second.metadata.mm_per_pixel/first.metadata.mm_per_pixel-1)>.005:
        raise InputError("Use the normalised orientation and matching spacing of already aligned sheet photos.")
    vertices,area=read_polygon(params.get("points"),first.shape)
    a,native_a=luminance_from_frame(first)
    b,native_b=luminance_from_frame(second)
    measured=area&native_a&native_b
    change=value_range(params.get("difference_minimum",.08),"Minimum original light change",.001,.9)
    changed=measured&(abs(b-a)>=change)
    return {
        "title":"Paired original paper light","annotation":vertices.tolist(),
        "statistics":{"joint_native_pixels":int(measured.sum()),"changed_native_pixels":int(changed.sum()),
                      "whole_reference_pixels":int(area.sum()),"original_pair_coverage":share(measured.sum(),area.sum())},
        "legend":"Compares original light on positions measured by both aligned paper scans.",
    },{"main":np.where(measured,b-a,np.nan),"support":measured,"selection":changed,"uncertain":area&~measured}
