% ex11: one-lane road r1 with an unmarked crossing k1 (tests TR5).
#program always.
is_road(r1).
is_lane(l1).
has_lane(r1,l1).

% ---- TSL* additions ------------------------------------------------------
is_sidewalk(w1;w2).
is_crossing(k1). unmarked(k1).
crossing_ends(k1,w1,w2).
cell(x1,k1,l1,1).
xpoint(p1,k1,r1). on_lane(p1,l1).
