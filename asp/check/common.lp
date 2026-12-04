% Shared part of checker mode and trace-following mode.
% A trace is given by facts exp(K,A): atom A holds in state K of the trace,
% and last(N): the index of the last state.
% Only the projected vocabulary is compared: vehicle lanes, lonr, lonro, and
% lonpr for tracked points (original TSL points).

#program always.
vehicle_lane(C,L) :- is_vehicle(C), is_lane(L), on_lane(C,L).
holds(vehicle_on_lane(C,L)) :- vehicle_lane(C,L).
holds(lonr(A,B,D))   :- lonr(A,B,D).
holds(lonro(A,B,D))  :- lonro(A,B,D).
holds(lonpr(A,P,D))  :- lonpr(A,P,D), tracked(P).
