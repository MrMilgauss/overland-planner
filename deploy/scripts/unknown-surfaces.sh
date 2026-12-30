# shellcheck shell=sh # the text of this file is appended to the commands of the merge container, which runs sh
# The ways whose surface the map does not say (D586), as one file the planner can bisect.
#
# This file is not run on its own: the map update appends its text to the commands of the merge container and calls
# `unknown_surfaces MERGED_MAP OUT_FILE` there, where osmium-tool and the merged map already are. A test runs the same
# text the same way with a real osmium, so the commands the Pi runs are the commands that were checked.
#
# Unknown is a way with neither `surface` nor `tracktype`. A way with a tracktype alone is left to the engine, and
# `smoothness` alone records no surface. Public kinds are motorway to residential with their links, `living_street`
# and `road`; minor kinds are `track`, `service` and any other kind its own tags open to motor vehicles.
#
# Format: the 8 bytes `UNREAD02`, then one record per way, ascending: 8 bytes, big-endian, `way_id * 4 + kind`,
# kind 0 for a public road, 1 for a track, 2 for a service road and 3 for a minor road of any other kind. The kind is
# recorded, and not only that the road is a minor one, because a plan that fails names it to the rider (D594).
# Big-endian keeps the records sorted by id as bytes, so a reader
# bisects a memory map of the file without reading it, and the id of a record is its first 62 bits. The first eight
# bytes say that the file is this list and not something else that happens to lie in its place. 8 bytes per way
# bounds the file: the 188 thousand unread ways of Piemonte take 1.5 MB, a whole-Alps map of 3 million 24 MB.
#
# Only osmium-tool and what debian:bookworm-slim holds are used: `perl` is perl-base, and `pack("Q>")` needs the
# 64-bit integers every Debian build of perl has.
unknown_surfaces() {
  set -e
  osmium tags-filter --overwrite --omit-referenced -o /tmp/unknown-highways.osm.pbf "$1" w/highway
  osmium tags-filter --overwrite --omit-referenced --invert-match \
    -o /tmp/unknown-unread.osm.pbf /tmp/unknown-highways.osm.pbf w/surface w/tracktype
  osmium cat --overwrite -o /tmp/unknown-unread.opl -f opl /tmp/unknown-unread.osm.pbf
  cat >/tmp/unknown-surfaces.pl <<\PERL
# One record per way of the OPL stream whose kind this map update counts; see the format above.
my %public = map { $_ => 1 } qw(motorway trunk primary secondary tertiary unclassified residential living_street road);
my %minor_kind = map { $_ => 1 } qw(track service);
my %open = map { $_ => 1 } qw(yes designated permissive destination);
my %shut = map { $_ => 1 } qw(no private agricultural forestry emergency military delivery customers);
my @records;
while (<STDIN>) {
  next unless /^w([0-9]+)/;
  my $id = $1;
  next unless / T([^ ]*)/;
  my %tag;
  for my $pair (split /,/, $1) {
    my ($key, $value) = split /=/, $pair, 2;
    $tag{$key} = defined $value ? $value : q{};
  }
  my $highway = $tag{highway};
  next unless defined $highway;
  next if exists $tag{surface} || exists $tag{tracktype};  # osmium took these ways out; read them out again
  (my $kind = $highway) =~ s/_link$//;
  my $motor;
  for my $key (qw(motorcar motor_vehicle vehicle access)) {
    if (exists $tag{$key}) { $motor = $tag{$key}; last; }
  }
  my $kind_number;
  if ($public{$kind}) {
    $kind_number = 0;
  } elsif ($minor_kind{$kind} && !(defined $motor && $shut{$motor})) {
    $kind_number = $kind eq q{track} ? 1 : 2;
  } elsif (defined $motor && $open{$motor}) {
    $kind_number = 3;
  } else {
    next;
  }
  push @records, pack(q{Q>}, $id * 4 + $kind_number);
}
print q{UNREAD02};
print for sort @records;
PERL
  perl /tmp/unknown-surfaces.pl </tmp/unknown-unread.opl >"$2.partial"
  mv "$2.partial" "$2"
}
