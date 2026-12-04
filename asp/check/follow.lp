% Trace-following mode: can TSL* reproduce a TSL trace, possibly with extra
% steps in which only TSL* atoms (pedestrians, phases, relations to new
% points) change?
% Load with: map (TSL*), scenario files, rules.lp, the TSL* modules,
% check/common.lp, this file, and a generated trace file (exp/2, last/1).
% Satisfiable iff the trace is reproducible within --imax steps.

#program initial.
pos(0).

#program dynamic.
{ advance }.
pos(K+1) :- 'pos(K), advance.
pos(K)   :- 'pos(K), not advance.

#program always.
tracked(P) :- is_point(P), not is_xpoint(P), not is_stop(P).
:- pos(K), exp(K,A), not holds(A).
:- pos(K), holds(A), not exp(K,A).

#program final.
:- pos(K), last(N), K != N.
