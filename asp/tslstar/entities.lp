% TSL* -- derived map structure (static).
% Declares crossing points and stop points as ordinary TSL points (C3) and
% derives pedestrian zones and their adjacency.
% Contributes nothing when the map has no TSL* facts.

#program always.

% ---- new points become TSL points (C3) --------------------------------
is_xpoint(P) :- xpoint(P,_,_).
is_point(P)  :- is_xpoint(P).
is_point(P)  :- is_stop(P).

% ---- cells ------------------------------------------------------------
is_cell(X) :- cell(X,_,_,_).
cell_lane(X,L) :- cell(X,_,L,_).
cell_point(X,P) :- cell(X,K,L,_), xpoint(P,K,R), has_lane(R,L).
last_cell(K,M) :- is_crossing(K), M = #max{ I : cell(_,K,_,I) }.
end_cell(X,K) :- cell(X,K,_,1).
end_cell(X,K) :- last_cell(K,M), cell(X,K,_,M).

% ---- zones and adjacency (symmetric) ----------------------------------
is_zone(Z) :- is_sidewalk(Z).
is_zone(Z) :- is_cell(Z).

zone_link(W1,W2) :- sidewalk_link(W1,W2).
zone_link(X,Y)   :- cell(X,K,_,I), cell(Y,K,_,I+1).
zone_link(W,X)   :- crossing_ends(K,W,_), cell(X,K,_,1).
zone_link(X,W)   :- crossing_ends(K,_,W), last_cell(K,M), cell(X,K,_,M).

zone_adj(A,B) :- zone_link(A,B).
zone_adj(B,A) :- zone_link(A,B).
