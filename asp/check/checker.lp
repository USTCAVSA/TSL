% Checker mode: is a fixed trace a valid TSL scenario?
% Load with: map (TSL), rules.lp, check/common.lp, this file, and a
% generated trace file (exp/2, last/1, initial facts, is_vehicle/1).
% Satisfiable iff the trace is valid; run with --imax = last + 1.

#program initial.
at(0).

#program dynamic.
at(T+1) :- 'at(T).

#program always.
tracked(P) :- is_point(P).
:- at(T), exp(T,A), not holds(A).
:- at(T), holds(A), not exp(T,A).

#program final.
:- at(T), last(N), T != N.
