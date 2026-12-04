% car.lp
#program always.
is_vehicle(c1;c2).

#program initial.
on_lane(c1,l1).
on_lane(c2,l2).
lonpr(c1,x1,behind).
lonpr(c2,x1,behind).

#program final.
:- not lonpr(c1,x1,ahead).
:- not lonpr(c2,x1,ahead).
