% map.lp
#program always.

is_road(r1).
is_lane(l1;l2).
has_lane(r1,l1).
has_lane(r1,l2).
left(l1,l2).

% ---- TSL* additions ------------------------------------------------------
% marked crosswalk k1 across both lanes of r1, from sidewalk w1 to w2
is_sidewalk(w1;w2).
is_crossing(k1). marked(k1).
crossing_ends(k1,w1,w2).
cell(x1,k1,l2,1). cell(x2,k1,l1,2).
xpoint(p1,k1,r1). on_lane(p1,l1). on_lane(p1,l2).
% stop line s1 before the crosswalk, controller j1 with one always-green phase
is_controller(j1).
is_stop(s1). stop_of(s1,j1). on_lane(s1,l1). on_lane(s1,l2).
successor(s1,p1,l1). successor(s1,p1,l2).
phase_of(j1,g). next_phase(j1,g,g). vgo(j1,g,s1).
