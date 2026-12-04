% TSL* -- conflicts, near conflicts and violations (derived, D3, D5).
% Only new predicates are derived (C2).

#program always.
% vehicle part of a conflict: on the lane under cell X, covering its point
veh_at_cell(C,X) :- is_vehicle(C), cell_lane(X,L), on_lane(C,L),
                    cell_point(X,P), lonpr(C,P,cover).
conflict(C,H,X) :- ped_at(H,X), is_cell(X), veh_at_cell(C,X).
had_conflict :- conflict(_,_,_).

% TR5 violation: being in a cell of an unmarked crossing
jaywalk(H,K) :- ped_at(H,X), cell(X,K,_,_), unmarked(K).

#program dynamic.
had_conflict :- 'had_conflict.

% near conflict: same cell in consecutive scenes, never in the same scene
near_conflict(C,H,X) :- 'veh_at_cell(C,X), ped_at(H,X),
                        not conflict(C,H,X), not 'conflict(C,H,X).
near_conflict(C,H,X) :- 'ped_at(H,X), is_cell(X), veh_at_cell(C,X),
                        not conflict(C,H,X), not 'conflict(C,H,X).
had_near_conflict :- near_conflict(_,_,_).
had_near_conflict :- 'had_near_conflict.

% TR3 violation: entering a stop point on its own lane when the signal
% showed stop in the previous scene (D3)
red_run(C,P) :- stop_of(P,J), is_vehicle(C),
                'lonpr(C,P,behind), lonpr(C,P,cover),
                'on_lane(C,L), on_lane(P,L),
                'phase(J,Ph), not vgo(J,Ph,P).

% TR4 violation: stepping from a sidewalk onto a signalised crosswalk when
% its pedestrian signal showed stop in the previous scene (D3)
ped_red(H,K) :- ped_signal(K,J), 'ped_at(H,W), is_sidewalk(W),
                ped_at(H,X), end_cell(X,K),
                'phase(J,Ph), not pgo(J,Ph,K).
