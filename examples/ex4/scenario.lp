% car.lp
#program always.
is_vehicle(c1).

#program initial.
on_lane(c1,l1).
lonpr(c1,x1,behind).

#program final.
:- not lonpr(c1,x2,ahead).
