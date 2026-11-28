"""Native rectangular contact-proof crops and registered source footprints."""
import numpy as np

from .colour import luminance_from_frame
from .cover import share
from .spatial import image_points, read_polygon, rectangle
from .values import InputError, integer, mapping, member, rounded, sequence, text_value


def default_crop_points(shape):
    h,w=shape
    span=max(3,int(w*.72))
    y0,y1=int(h*.11),int(h*.85)
    a,b=int(w*.07),int(w*.18)
    return [[a,y0],[a+span-1,y1],[b,y0],[b+span-1,y1]]


def box_bounds(points,shape):
    ys,xs=rectangle(points,shape)
    return [int(xs.start),int(ys.start),int(xs.stop-1),int(ys.stop-1)]


def fixed_bounds(raw,shape,description):
    left,top,right,bottom=sequence(raw,description,4,4)
    height,width=shape
    x=integer(left,description+" left",0,width-1)
    y=integer(top,description+" top",0,height-1)
    return [x,y,integer(right,description+" right",x,width-1),integer(bottom,description+" bottom",y,height-1)]


def box_mask(bounds,shape):
    left,top,right,bottom=bounds
    region=np.zeros(shape,dtype=bool)
    region[top:bottom+1,left:right+1]=True
    corners=[[left,top],[right,top],[right,bottom],[left,bottom]]
    return corners,region


def ordinary_subjects(raw,shape):
    if raw is None:
        return []
    subjects=[]
    for entry in sequence(raw,"Registered original photographs",1,18):
        item=mapping(entry,"Original photo register")
        subjects.append({
            "label":text_value(item.get("label",""),"Original photo identifier",60),
            "body_xyxy":fixed_bounds(item.get("body_xyxy"),shape,"Original subject bounds"),
            "witness_xyxy":fixed_bounds(item.get("witness_xyxy"),shape,"Original source witness bounds"),
        })
    names={row["label"] for row in subjects}
    if len(names)!=len(subjects):
        raise InputError("Use a distinct name for each original photograph.")
    return subjects


def proof_ledger(frame,params):
    marks=image_points(params.get("points") or default_crop_points(frame.shape),frame.shape,
                       "Two points for each fixed paper window",4,4)
    registered=ordinary_subjects(params.get("subjects"),frame.shape)
    light,native=luminance_from_frame(frame)
    candidates=[]
    union=np.zeros(frame.shape,dtype=bool)
    bounds=[box_bounds(pair.tolist(),frame.shape) for pair in (marks[:2],marks[2:])]
    spans={(x1-x0+1,y1-y0+1) for x0,y0,x1,y1 in bounds}
    if len(spans)!=1:
        raise InputError("Both proof windows must use the same original paper width and height.")
    dimensions=list(spans)[0]
    for number,box in enumerate(bounds,start=1):
        corners,region=box_mask(box,frame.shape)
        measured=region&native
        union|=region
        candidates.append({
            "window":number,"bounds_xyxy":box,"corners":corners,"paper_size_px":list(dimensions),
            "paper_size_mm":[rounded(n*frame.metadata.mm_per_pixel,5) for n in dimensions],
            "expected_paper_pixels":int(region.sum()),"measured_paper_pixels":int(measured.sum()),
            "measured_paper_coverage":share(measured.sum(),region.sum()),"grid":list(frame.shape),
            "scale_mm":frame.metadata.mm_per_pixel,"subjects":registered,
        })
    choice=member(params.get("proof_window","auto"),("auto","first","second"),"Paper window")
    default=max(candidates,key=lambda row:row["measured_paper_pixels"]) if choice=="auto" else candidates[choice=="second"]
    _,chosen=box_mask(default["bounds_xyxy"],frame.shape)
    observed=union&native
    return {
        "title":"Contact proof crop ledger","annotation":default["corners"],
        "statistics":{"listed_paper_windows":len(candidates),"registered_originals":len(registered),
                      "paper_width_px":dimensions[0],"paper_height_px":dimensions[1],
                      "chosen_window":default["window"]},
        "windows":candidates,"source_register":registered,"guidance":default,
        "legend":"Compares two fixed equal paper windows and stores the actual selected crop coordinates.",
    },{"main":np.where(observed,light,np.nan),"support":observed,"selection":chosen,"uncertain":union&~native}


def native_cut(frame, raw_bounds):
    left,top,right,bottom=fixed_bounds(raw_bounds,frame.shape,"Saved contact proof bounds")
    rgb=frame.rgb[top:bottom+1,left:right+1]
    mask=frame.valid[top:bottom+1,left:right+1]
    return np.dstack((rgb, np.uint8(mask)*255))


def source_register_view(frame,params):
    photo_bounds,region=read_polygon(params.get("points"),frame.shape)
    originals=ordinary_subjects(params.get("subjects"),frame.shape)
    tags=np.zeros(frame.shape,dtype=bool)
    light,native=luminance_from_frame(frame)
    rows=[]
    for photo in originals:
        _,body=box_mask(photo["body_xyxy"],frame.shape)
        _,identity=box_mask(photo["witness_xyxy"],frame.shape)
        tags|=identity
        rows.append({**photo,"measured_body_pixels":int((body&native).sum()),
                     "measured_source_witness_pixels":int((identity&native).sum())})
    observed=region&native
    return {
        "title":"Registered original-photo evidence","annotation":photo_bounds.tolist(),
        "statistics":{"registered_sources":len(rows),"measured_paper_pixels":int(observed.sum()),
                      "registered_witness_pixels":int((tags&observed).sum())},
        "sources":rows,"legend":"Shows original photographed subject and source-mark registers on the uncropped proof.",
    },{"main":np.where(observed,light,np.nan),"support":observed,"selection":tags&region}
