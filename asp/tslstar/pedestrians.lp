% TSL* -- pedestrians (PP1).
% Every rule is guarded by a pedestrian (C2).

#program always.
ped_located(H) :- ped_at(H,_).
:- is_pedestrian(H), not ped_located(H).
:- ped_at(H,Z1), ped_at(H,Z2), Z1 != Z2.
:- ped_at(H,Z), not is_zone(Z).

#program dynamic.
% PP1: stay in the previous zone or move to an adjacent one.
zone_cand(H,Z0) :- is_pedestrian(H), 'ped_at(H,Z0).
zone_cand(H,Z)  :- is_pedestrian(H), 'ped_at(H,Z0), zone_adj(Z0,Z).
1{ ped_at(H,Z) : zone_cand(H,Z) }1 :- is_pedestrian(H).
