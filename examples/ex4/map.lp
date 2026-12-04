% map.lp
#program always.
is_lane(l1;l2;l3).
is_road(r1;r2;r3).
has_lane(r1,l1).
has_lane(r2,l2).
has_lane(r3,l3).
is_cross(x1;x2).
on_lane(x1,l1).
on_lane(x1,l2).
on_lane(x2,l1).
on_lane(x2,l3).
successor(x1,x2,l1).
