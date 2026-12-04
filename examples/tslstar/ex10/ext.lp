% ex10, TSL* part: the car passes the crosswalk, the pedestrian crosses it.
#program always.
is_pedestrian(h1).
#program initial.
lonpr(c1,s1,behind). lonpr(c1,p1,behind).
ped_at(h1,w1).
phase(j1,v).
#program final.
:- not lonpr(c1,p1,ahead).
:- not ped_at(h1,w2).
