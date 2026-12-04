% car.lp
#program always.
is_vehicle(c1;c2).

#program initial.
on_lane(c1,l1).
lonpr(c1,n1,behind).
on_lane(c2,l4).
lonpr(c2,n4,behind).

#program final.
:- not on_lane(c1,l5).
:- not lonpr(c1,n5,ahead).
:- not on_lane(c2,l2).
:- not lonpr(c2,n2,ahead).
