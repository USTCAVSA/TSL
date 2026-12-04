% car.lp
#program always.
is_vehicle(c1;c2;c3).
on_lane(c2,l1).
:- on_lane(c2,l2).
lonpr(c1,p1,ahead).
lonpr(c1,p2,behind).
lonpr(c2,p2,behind).
lonpr(c2,p1,ahead).
lonpr(c3,p2,ahead).
lonpr(c3,p1,behind).

#program initial.
on_lane(c1,l1).
on_lane(c2,l1).
on_lane(c3,l3).
lonr(c2,c1,ahead).

#program final.
:- not lonr(c1,c2,ahead).
:- on_lane(c1,l2).
