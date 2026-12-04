% map.lp
#program always.
is_lane(l1;l2;l3).
is_road(r1;r2).
has_lane(r1,l1).
has_lane(r1,l2).
has_lane(r2,l3).
is_overlap(p1;p2).
on_lane(p1,l2).
on_lane(p1,l3).
on_lane(p2,l2).
on_lane(p2,l3).
left(l2,l1).
successor(p1,p2,l2).
successor(p2,p1,l3).
overlap(p1,p2).
