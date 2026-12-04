% map.lp
#program always.

is_road(r1;r2).
is_lane(l1;l2).
has_lane(r1,l1).
has_lane(r2,l2).
is_cross(x1).
on_lane(x1,l1).
on_lane(x1,l2).

% ---- TSL* additions ------------------------------------------------------
is_sidewalk(w1;w2;w3;w4).
is_crossing(k1;k2). marked(k1;k2).
crossing_ends(k1,w1,w2). cell(x11,k1,l1,1). xpoint(p1,k1,r1). on_lane(p1,l1).
crossing_ends(k2,w3,w4). cell(x21,k2,l2,1). xpoint(p2,k2,r2). on_lane(p2,l2).
is_controller(j1).
is_stop(s1;s2). stop_of(s1,j1). stop_of(s2,j1).
on_lane(s1,l1). on_lane(s2,l2).
successor(s1,p1,l1). successor(p1,x1,l1).
successor(s2,p2,l2). successor(p2,x1,l2).
phase_of(j1,g). next_phase(j1,g,g). vgo(j1,g,s1). vgo(j1,g,s2).
