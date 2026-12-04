% ex10: one-lane road r1 with a signalised crosswalk k1 (tests TR3 and TR4).
#program always.
is_road(r1).
is_lane(l1).
has_lane(r1,l1).

% ---- TSL* additions ------------------------------------------------------
is_sidewalk(w1;w2).
is_crossing(k1). marked(k1).
crossing_ends(k1,w1,w2).
cell(x1,k1,l1,1).
xpoint(p1,k1,r1). on_lane(p1,l1).
% stop line s1 before the crosswalk; controller j1 alternates between
% phase v (vehicles go) and phase p (pedestrians go)
is_controller(j1).
is_stop(s1). stop_of(s1,j1). on_lane(s1,l1).
successor(s1,p1,l1).
ped_signal(k1,j1).
phase_of(j1,v). phase_of(j1,p).
next_phase(j1,v,p). next_phase(j1,p,v).
vgo(j1,v,s1). pgo(j1,p,k1).
