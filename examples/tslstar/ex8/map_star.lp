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
% controller j1 with stop lines s1 (on l1) and s2 (on l2) before x1;
% phases: a = r1 green, b = all red, c = r2 green, d = all red, cyclic.
is_controller(j1).
is_stop(s1;s2). stop_of(s1,j1). stop_of(s2,j1).
on_lane(s1,l1). on_lane(s2,l2).
successor(s1,x1,l1). successor(s2,x1,l2).
phase_of(j1,a). phase_of(j1,b). phase_of(j1,c). phase_of(j1,d).
next_phase(j1,a,b). next_phase(j1,b,c). next_phase(j1,c,d). next_phase(j1,d,a).
vgo(j1,a,s1). vgo(j1,c,s2).
