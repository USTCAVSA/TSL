% ex11, TSL* part: the car passes the crossing point, and the pedestrian
% must get to the other side, which is only possible by jaywalking.
#program always.
is_pedestrian(h1).
#program initial.
lonpr(c1,p1,behind).
ped_at(h1,w1).
#program final.
:- not lonpr(c1,p1,ahead).
:- not ped_at(h1,w2).
