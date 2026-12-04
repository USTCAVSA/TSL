% TSL* -- signal controllers (SP1).
% Every rule is guarded by a controller (C2).

#program always.
has_phase(J) :- phase(J,_).
:- is_controller(J), not has_phase(J).
:- phase(J,P1), phase(J,P2), P1 != P2.
:- phase(J,P), not phase_of(J,P).

#program dynamic.
% SP1: stay in the previous phase or move to the next one.
phase_cand(J,P0) :- is_controller(J), 'phase(J,P0).
phase_cand(J,P)  :- is_controller(J), 'phase(J,P0), next_phase(J,P0,P).
1{ phase(J,P) : phase_cand(J,P) }1 :- is_controller(J).
