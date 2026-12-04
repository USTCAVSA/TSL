% E7: one-way road r1 with two lanes and a marked crosswalk k1.
#program always.
is_road(r1).
is_lane(l1;l2).
has_lane(r1,l1). has_lane(r1,l2).
left(l2,l1).

% ---- TSL* additions ------------------------------------------------------
is_sidewalk(w1;w2).
is_crossing(k1). marked(k1).
crossing_ends(k1,w1,w2).          % w1 borders l1, w2 borders l2
cell(x1,k1,l1,1). cell(x2,k1,l2,2).
xpoint(p1,k1,r1). on_lane(p1,l1). on_lane(p1,l2).
