# nwexpress summary

kit: a82ce32eed630971b86b5cd7d8a1626346f747e559510c09aaefa030ae5a1967 commit: none

## Request coverage

- S1: Card: t-1301
  - not-testable (challenge this): the card number names the request, it promises nothing
- S2: On 2026-12-24 an update of the road map failed after 5.3 hours at the merge ("Node ID twice in input").
  - promises: P1, P3
  - tests P1: tests.deploy.test_tiles_refresh_same_day::test_every_region_of_an_update_is_downloaded_from_the_address_of_one_and_the_same_day[three regions]
  - tests P3: tests.deploy.test_tiles_refresh_same_day::test_an_update_that_cannot_have_one_day_for_every_region_stops_and_keeps_the_current_map[no file of the day]
- S3: France's extract was of 23 December, those of Italy, Spain and Switzerland of 24 December.
  - promises: P1
  - tests P1: tests.deploy.test_tiles_refresh_same_day::test_every_region_of_an_update_is_downloaded_from_the_address_of_one_and_the_same_day[three regions]
- S4: `deploy/scripts/tiles-refresh.sh` downloads each region one after the other from its `-latest.osm.pbf` address, and Geofabrik publishes new files shortly after midnight.
  - promises: P1, P2
  - tests P1: tests.deploy.test_tiles_refresh_same_day::test_every_region_of_an_update_is_downloaded_from_the_address_of_one_and_the_same_day[three regions]
  - tests P2: tests.deploy.test_tiles_refresh_same_day::test_a_region_the_service_has_already_published_again_is_taken_of_the_day_the_others_have[in the middle]
- S5: The owner read only that the regions could not be merged.
  - promises: P9
  - tests P9: tests.unit.application.roadmap.test_messages::test_an_update_whose_regions_were_not_all_of_one_day_says_so_and_keeps_the_current_map[with a kept change-with a map date]
- S6: A second way to the same fault: a change of regions (D578) uses again the kept downloads of the regions that stay, of whatever day they are, beside a fresh download of today.
  - promises: P5
  - tests P5: tests.deploy.test_tiles_refresh_same_day::test_a_change_downloads_only_the_region_it_adds_of_the_day_the_kept_downloads_hold
- S7: Facts read from the service on 2026-12-29 (HEAD requests):
  - not-testable (challenge this): a heading over the facts read from the service
- S8: - `<region>-latest.osm.pbf` answers 307 to `<region>-YYMMDD.osm.pbf` in the same folder (`italy-latest` to `italy-261228`).
  - promises: P2
  - tests P2: tests.deploy.test_tiles_refresh_same_day::test_a_region_the_service_has_already_published_again_is_taken_of_the_day_the_others_have[in the middle]
- S9: Some addresses answer 301 to another folder first (`europe/italy-latest` to `europe/italy/italy-latest`).
  - promises: P2
  - tests P2: tests.deploy.test_tiles_refresh_same_day::test_a_region_the_service_has_already_published_again_is_taken_of_the_day_the_others_have[in the middle]
- S10: - The day in the name is the day of the data.
  - promises: P2
  - tests P2: tests.deploy.test_tiles_refresh_same_day::test_a_region_the_service_has_already_published_again_is_taken_of_the_day_the_others_have[in the middle]
- S11: `switzerland-261228.osm.pbf` has Last-Modified 2026-12-29 00:24:43 GMT, so Last-Modified is one day later than the name.
  - not-testable (challenge this): a fact of the service (Last-Modified is one day after the name), used to keep the map date as it is
- S12: - Kept: the last 7 days (261222 to 261228 answered 200, 261221 answered 404) and the first of a month for some months (261201, 261101, 261001).
  - promises: P8
  - tests P8: tests.unit.application.roadmap.test_road_map_service::test_a_change_that_adds_a_region_counts_the_kept_downloads_while_the_service_still_has_their_day[seven days old]
- S13: A dated file does not change.
  - promises: P1
  - tests P1: tests.deploy.test_tiles_refresh_same_day::test_every_region_of_an_update_is_downloaded_from_the_address_of_one_and_the_same_day[three regions]
- S14: Observed on the base:
  - not-testable (challenge this): a heading over what was observed on the base
- S15: - `tests/deploy/test_tiles_refresh_regions.py::test_each_region_is_downloaded_on_its_own_with_its_border_fetched_first` pins that the pairs sent to the download are the `-latest` addresses.
  - promises: P1
  - tests P1: tests.deploy.test_tiles_refresh_same_day::test_every_region_of_an_update_is_downloaded_from_the_address_of_one_and_the_same_day[three regions]
- S16: - `failure_message("mixed_days", map_date=2026-12-25, kept=True)` prints: `The rebuild didn't finish: something went wrong.
  - promises: P9
  - tests P9: tests.unit.application.roadmap.test_messages::test_an_update_whose_regions_were_not_all_of_one_day_says_so_and_keeps_the_current_map[with a kept change-with a map date]
- S17: The previous road map is back (map data 25 December 2026); nothing is lost.
  - promises: P9
  - tests P9: tests.unit.application.roadmap.test_messages::test_an_update_whose_regions_were_not_all_of_one_day_says_so_and_keeps_the_current_map[with a kept change-with a map date]
- S18: Your change is kept: have a look at the Pi, then press "Try again".`
  - promises: P9
  - tests P9: tests.unit.application.roadmap.test_messages::test_an_update_whose_regions_were_not_all_of_one_day_says_so_and_keeps_the_current_map[with a kept change-with a map date]
- S19: - `failure_message("cancelled", ...)` says `Your current map is kept` where the others say `The previous road map is back`.
  - promises: P10
  - tests P10: tests.unit.application.roadmap.test_messages::test_every_failure_code_is_told_in_plain_words_with_the_previous_map_and_the_kept_change
- S20: Separate, small: the weekly run of 2026-12-28 failed on `test_an_unknown_objective_is_refused_and_even_a_drivable_speed_beside_it_changes_nothing` in `tests/unit/application/catalog/test_project_service.py`.
  - not-testable (challenge this): the weekly run's failure is the reason for the test correction; no test can observe what a generator did not generate
- S21: Its generator of unknown goals leaves out only "distance" and "time", but "corners" is a known goal since 2026-12-26.
  - not-testable (challenge this): the generator leaves out two of the three goals; the correction is in the test itself, shown by a run of 2000 examples
- S22: The product is right, the test is outdated.
  - not-testable (challenge this): the planner already refuses every unknown goal, so no production promise follows
- S23: - `deploy/scripts/tiles-refresh.sh` (and `lib.sh` where the notes are written): one data day per update, for a list of regions and for the eight default extracts.
  - promises: P1, P2
  - tests P1: tests.deploy.test_tiles_refresh_same_day::test_every_region_of_an_update_is_downloaded_from_the_address_of_one_and_the_same_day[three regions]
  - tests P2: tests.deploy.test_tiles_refresh_same_day::test_a_region_the_service_has_already_published_again_is_taken_of_the_day_the_others_have[in the middle]
- S24: - The planner: the new failure code and its sentence; the download figure of Review that agrees with the new rule for kept downloads.
  - promises: P8, P9
  - tests P8: tests.unit.application.roadmap.test_road_map_service::test_a_change_that_adds_a_region_counts_the_kept_downloads_while_the_service_still_has_their_day[seven days old]
  - tests P9: tests.unit.application.roadmap.test_messages::test_an_update_whose_regions_were_not_all_of_one_day_says_so_and_keeps_the_current_map[with a kept change-with a map date]
- S25: - The corrected weekly test, as its own `test:` commit.
  - not-testable (challenge this): a rule about the commit, kept by committing the corrected test on its own as test:
- S26: - Documents: the last paragraph of "The Road map screen" and the sentences on kept downloads in `docs/user-guide.md`; steps 2 and "Known problem" in "Updating the map" of `docs/operations.md`; Amendment 5 in `docs/product/architecture/adr-020-road-map-regions-chosen-in-the-app.md`; the header comments of the scripts; `docs/evolution/README.md`: one line for this delivery (with a short record like `2026-12-15-stop-time-split.md`) and one line for the copy of a trip (commit 46ddc97f, 2026-12-28), which was never added.
  - not-testable (challenge this): documents are read, never pinned by a test (nw-test-design-mandates 3.7)
- S27: - Do not change `docs/product/roadmap.md`: the host does that at the end.
  - not-testable (challenge this): a rule about what not to touch, kept by leaving roadmap.md out of the change
- S28: Owner: all regions of one update come from the same day; when that is not possible the update stops, the current map keeps working and the page says why in plain words.
  - promises: P1, P3, P9
  - tests P1: tests.deploy.test_tiles_refresh_same_day::test_every_region_of_an_update_is_downloaded_from_the_address_of_one_and_the_same_day[three regions]
  - tests P3: tests.deploy.test_tiles_refresh_same_day::test_an_update_that_cannot_have_one_day_for_every_region_stops_and_keeps_the_current_map[no file of the day]
  - tests P9: tests.unit.application.roadmap.test_messages::test_an_update_whose_regions_were_not_all_of_one_day_says_so_and_keeps_the_current_map[with a kept change-with a map date]
- S29: Route Express, size S.
  - not-testable (challenge this): the route and the size of the delivery
- S30: No deploy: the executor never touches the Pi, and never pushes.
  - not-testable (challenge this): a rule for the executor, no deploy and no push
- S31: The host pushes and merges.
  - not-testable (challenge this): the host pushes and merges
- S32: Host decisions (record them as D580 to D584 in the ADR amendment; change one only with a recorded reason):
  - not-testable (challenge this): a heading over the host decisions
- S33: - D580.
  - not-testable (challenge this): the number of the decision
- S34: The day of an update is found once, before anything is downloaded: ask each region's `-latest` address where it leads (HEAD, redirects followed, one request at a time) and read YYMMDD from the final name.
  - promises: P2
  - tests P2: tests.deploy.test_tiles_refresh_same_day::test_a_region_the_service_has_already_published_again_is_taken_of_the_day_the_others_have[in the middle]
- S35: The day is the oldest of those days.
  - promises: P2
  - tests P2: tests.deploy.test_tiles_refresh_same_day::test_a_region_the_service_has_already_published_again_is_taken_of_the_day_the_others_have[in the middle]
- S36: Every region must then have its file of that day (HEAD answers 200).
  - promises: P1, P3
  - tests P1: tests.deploy.test_tiles_refresh_same_day::test_every_region_of_an_update_is_downloaded_from_the_address_of_one_and_the_same_day[three regions]
  - tests P3: tests.deploy.test_tiles_refresh_same_day::test_an_update_that_cannot_have_one_day_for_every_region_stops_and_keeps_the_current_map[no file of the day]
- S37: The download uses only the dated addresses.
  - promises: P1
  - tests P1: tests.deploy.test_tiles_refresh_same_day::test_every_region_of_an_update_is_downloaded_from_the_address_of_one_and_the_same_day[three regions]
- S38: A download that lasts past midnight, or for some days, still gets one day.
  - promises: P1
  - tests P1: tests.deploy.test_tiles_refresh_same_day::test_every_region_of_an_update_is_downloaded_from_the_address_of_one_and_the_same_day[three regions]
- S39: - D581.
  - not-testable (challenge this): the number of the decision
- S40: A change of regions uses the kept downloads again only when all the kept ones it would use record the same day and every region to download still has its file of that day; the download then takes that day.
  - promises: P5
  - tests P5: tests.deploy.test_tiles_refresh_same_day::test_a_change_downloads_only_the_region_it_adds_of_the_day_the_kept_downloads_hold
- S41: Otherwise all regions are downloaded, of the day found as in D580.
  - promises: P6
  - tests P6: tests.deploy.test_tiles_refresh_same_day::test_a_change_whose_kept_downloads_do_not_hold_one_day_downloads_every_region_of_one_fresh_day[days differ]
- S42: A kept record therefore gains its data day.
  - promises: P7
  - tests P7: tests.deploy.test_tiles_refresh_same_day::test_each_kept_download_holds_the_day_of_its_map_data_and_the_note_tells_it_to_the_planner
- S43: A record without a day (made before this delivery) is not used again: its region is downloaded.
  - promises: P6
  - tests P6: tests.deploy.test_tiles_refresh_same_day::test_a_change_whose_kept_downloads_do_not_hold_one_day_downloads_every_region_of_one_fresh_day[days differ]
- S44: A change that only removes regions needs no request to the service when its kept downloads share one day.
  - promises: P5
  - tests P5: tests.deploy.test_tiles_refresh_same_day::test_a_change_downloads_only_the_region_it_adds_of_the_day_the_kept_downloads_hold
- S45: - D582.
  - not-testable (challenge this): the number of the decision
- S46: When no single day can be had (a dated file is missing, a final name shows no day, a dated file is gone during the download), the refresh stops with the code `mixed_days` before the merge, and before the routing engine is stopped.
  - promises: P3
  - tests P3: tests.deploy.test_tiles_refresh_same_day::test_an_update_that_cannot_have_one_day_for_every_region_stops_and_keeps_the_current_map[no file of the day]
- S47: When the service does not answer at all, the code stays `download`.
  - promises: P4
  - tests P4: tests.deploy.test_tiles_refresh_same_day::test_a_service_that_does_not_answer_at_all_stops_the_update_as_a_download_that_failed
- S48: A region whose border is missing keeps `region_missing`.
  - promises: P3
  - tests P3: tests.deploy.test_tiles_refresh_same_day::test_an_update_that_cannot_have_one_day_for_every_region_stops_and_keeps_the_current_map[no file of the day]
- S49: - D583.
  - not-testable (challenge this): the number of the decision
- S50: Review must not promise a small download when the Pi will download everything.
  - promises: P8
  - tests P8: tests.unit.application.roadmap.test_road_map_service::test_a_change_that_adds_a_region_counts_the_kept_downloads_while_the_service_still_has_their_day[seven days old]
- S51: The refresh's note `downloads.txt` tells the planner the day of the kept downloads.
  - promises: P7
  - tests P7: tests.deploy.test_tiles_refresh_same_day::test_each_kept_download_holds_the_day_of_its_map_data_and_the_note_tells_it_to_the_planner
- S52: The planner counts them as kept for a change that adds a region only while that day is at most 6 days before today (UTC); for a change that only removes regions, always.
  - promises: P8
  - tests P8: tests.unit.application.roadmap.test_road_map_service::test_a_change_that_adds_a_region_counts_the_kept_downloads_while_the_service_still_has_their_day[seven days old]
- S53: No day in the note: nothing is kept.
  - promises: P8
  - tests P8: tests.unit.application.roadmap.test_road_map_service::test_a_change_that_adds_a_region_counts_the_kept_downloads_while_the_service_still_has_their_day[seven days old]
- S54: This is a rule of the domain, with no request to the service.
  - promises: P8
  - tests P8: tests.unit.application.roadmap.test_road_map_service::test_a_change_that_adds_a_region_counts_the_kept_downloads_while_the_service_still_has_their_day[seven days old]
- S55: The planner and the scripts are deployed together, but a note written by the older script must read well (nothing kept, its speed still used).
  - promises: P8
  - tests P8: tests.unit.application.roadmap.test_road_map_service::test_a_change_that_adds_a_region_counts_the_kept_downloads_while_the_service_still_has_their_day[seven days old]
- S56: - D584.
  - not-testable (challenge this): the number of the decision
- S57: The disk check and the download total use what will really be downloaded after D581.
  - promises: P6
  - tests P6: tests.deploy.test_tiles_refresh_same_day::test_a_change_whose_kept_downloads_do_not_hold_one_day_downloads_every_region_of_one_fresh_day[days differ]
- S58: - Requests to the service go through `valhalla-fetch`, the only service with egress (D239).
  - promises: P2
  - tests P2: tests.deploy.test_tiles_refresh_same_day::test_a_region_the_service_has_already_published_again_is_taken_of_the_day_the_others_have[in the middle]
- S59: No new dependency.
  - not-testable (challenge this): no dependency is added; checked by reading the change and the container scripts
- S60: Downloads stay one at a time.
  - promises: P2
  - tests P2: tests.deploy.test_tiles_refresh_same_day::test_a_region_the_service_has_already_published_again_is_taken_of_the_day_the_others_have[in the middle]
- S61: The request file of the planner, the `address=` of a kept record and `pbf_url` of the map record keep the `-latest` address, and the strict checks of `road-map-runner.sh` stay as strict as they are.
  - promises: P7
  - tests P7: tests.deploy.test_tiles_refresh_same_day::test_each_kept_download_holds_the_day_of_its_map_data_and_the_note_tells_it_to_the_planner
- S62: - Addresses the service redirects to are input from outside: accept a dated name only by a fixed pattern, and take it no further than the origin of the region's own address.
  - promises: P3
  - tests P3: tests.deploy.test_tiles_refresh_same_day::test_an_update_that_cannot_have_one_day_for_every_region_stops_and_keeps_the_current_map[no file of the day]
- S63: Nothing is evaluated.
  - not-testable (challenge this): nothing read from outside is evaluated; checked by reading the scripts
- S64: - Keep it small: no setting, no new screen, no change of the request schema.
  - not-testable (challenge this): no setting, screen or schema change; checked by reading the change
- S65: - The owner reads the page: plain words, no jargon, no code names.
  - promises: P9
  - tests P9: tests.unit.application.roadmap.test_messages::test_an_update_whose_regions_were_not_all_of_one_day_says_so_and_keeps_the_current_map[with a kept change-with a map date]
- S66: - Local machine: under 4 GB of free disk.
  - not-testable (challenge this): a limit of this machine, kept by running no heavy job
- S67: No docker, flock or shellcheck here; the offline shims of `tests/deploy` stand for them, and CI runs the rest.
  - not-testable (challenge this): a limit of this machine; the offline shims stand for docker and flock
- S68: Remove temporary folders after each run.
  - not-testable (challenge this): a rule for the executor about temporary folders
- S69: Do not run `make mutate` here.
  - not-testable (challenge this): a rule for the executor about mutation testing
- S70: 1.
  - not-testable (challenge this): the number of the acceptance item
- S71: Every `.osm.pbf` address a refresh downloads carries one and the same day, and none ends in `-latest.osm.pbf` [domain: a list of 2 and of 3 regions, and the eight default extracts].
  - promises: P1
  - tests P1: tests.deploy.test_tiles_refresh_same_day::test_every_region_of_an_update_is_downloaded_from_the_address_of_one_and_the_same_day[three regions]
- S72: Checked by offline cases in `tests/deploy` that read the arguments of the download run.
  - promises: P1
  - tests P1: tests.deploy.test_tiles_refresh_same_day::test_every_region_of_an_update_is_downloaded_from_the_address_of_one_and_the_same_day[three regions]
- S73: 2.
  - not-testable (challenge this): the number of the acceptance item
- S74: When the regions' newest days differ (the service publishes while the refresh starts: one region already at day D+1, the others at D), the download takes day D for each region [domain: the newer region first, in the middle and last in the list of 3].
  - promises: P2
  - tests P2: tests.deploy.test_tiles_refresh_same_day::test_a_region_the_service_has_already_published_again_is_taken_of_the_day_the_others_have[in the middle]
- S75: Checked by offline cases in `tests/deploy`.
  - promises: P2
  - tests P2: tests.deploy.test_tiles_refresh_same_day::test_a_region_the_service_has_already_published_again_is_taken_of_the_day_the_others_have[in the middle]
- S76: 3.
  - not-testable (challenge this): the number of the acceptance item
- S77: When one region has no file of the day, when a final name shows no day, or when a dated file answers 404 during the download [domain: these three cases], the refresh ends with code `mixed_days`, no merge and no build ran, valhalla was not stopped, `routing.env` is unchanged, and the kept downloads are as they were.
  - promises: P3
  - tests P3: tests.deploy.test_tiles_refresh_same_day::test_an_update_that_cannot_have_one_day_for_every_region_stops_and_keeps_the_current_map[no file of the day]
- S78: Checked by offline cases in `tests/deploy`.
  - promises: P3
  - tests P3: tests.deploy.test_tiles_refresh_same_day::test_an_update_that_cannot_have_one_day_for_every_region_stops_and_keeps_the_current_map[no file of the day]
- S79: 4.
  - not-testable (challenge this): the number of the acceptance item
- S80: When the service does not answer while the day is looked for, the refresh ends with code `download`, with the same state left behind as in 3.
  - promises: P4
  - tests P4: tests.deploy.test_tiles_refresh_same_day::test_a_service_that_does_not_answer_at_all_stops_the_update_as_a_download_that_failed
- S81: Checked by an offline case.
  - promises: P4
  - tests P4: tests.deploy.test_tiles_refresh_same_day::test_a_service_that_does_not_answer_at_all_stops_the_update_as_a_download_that_failed
- S82: 5.
  - not-testable (challenge this): the number of the acceptance item
- S83: A change of regions with kept downloads of one recorded day, where the added region still has that day, downloads only the added region, of that day.
  - promises: P5
  - tests P5: tests.deploy.test_tiles_refresh_same_day::test_a_change_downloads_only_the_region_it_adds_of_the_day_the_kept_downloads_hold
- S84: Checked by an offline case.
  - promises: P5
  - tests P5: tests.deploy.test_tiles_refresh_same_day::test_a_change_downloads_only_the_region_it_adds_of_the_day_the_kept_downloads_hold
- S85: 6.
  - not-testable (challenge this): the number of the acceptance item
- S86: A change downloads every region, of one fresh day, in each of these [domain: the kept downloads record different days; a kept record has no day; the added region no longer has the kept day].
  - promises: P6
  - tests P6: tests.deploy.test_tiles_refresh_same_day::test_a_change_whose_kept_downloads_do_not_hold_one_day_downloads_every_region_of_one_fresh_day[days differ]
- S87: Checked by offline cases.
  - promises: P6
  - tests P6: tests.deploy.test_tiles_refresh_same_day::test_a_change_whose_kept_downloads_do_not_hold_one_day_downloads_every_region_of_one_fresh_day[days differ]
- S88: The disk check and `download_total_bytes` then count the full list of regions [domain: these three cases].
  - promises: P6
  - tests P6: tests.deploy.test_tiles_refresh_same_day::test_a_change_whose_kept_downloads_do_not_hold_one_day_downloads_every_region_of_one_fresh_day[days differ]
- S89: 7.
  - not-testable (challenge this): the number of the acceptance item
- S90: A change that only removes regions, with kept downloads of one recorded day, downloads no region, whatever the age of that day [domain: 1 day and 60 days].
  - promises: P5
  - tests P5: tests.deploy.test_tiles_refresh_same_day::test_a_change_downloads_only_the_region_it_adds_of_the_day_the_kept_downloads_hold
- S91: Checked by offline cases.
  - promises: P5
  - tests P5: tests.deploy.test_tiles_refresh_same_day::test_a_change_downloads_only_the_region_it_adds_of_the_day_the_kept_downloads_hold
- S92: 8.
  - not-testable (challenge this): the number of the acceptance item
- S93: After a refresh that ended well, each kept record holds the data day, and `downloads.txt` tells it to the planner; the planner reads the note back [domain: a note with a day, the older note without one, a note with a day that is not valid].
  - promises: P7
  - tests P7: tests.deploy.test_tiles_refresh_same_day::test_each_kept_download_holds_the_day_of_its_map_data_and_the_note_tells_it_to_the_planner
- S94: A speed measured before is still used with the older note.
  - promises: P7
  - tests P7: tests.deploy.test_tiles_refresh_same_day::test_each_kept_download_holds_the_day_of_its_map_data_and_the_note_tells_it_to_the_planner
- S95: Checked by an offline case in `tests/deploy` and unit or integration cases of the change queue.
  - promises: P7
  - tests P7: tests.deploy.test_tiles_refresh_same_day::test_each_kept_download_holds_the_day_of_its_map_data_and_the_note_tells_it_to_the_planner
- S96: 9.
  - not-testable (challenge this): the number of the acceptance item
- S97: The planner's download figure and time for a change that adds a region count the kept downloads when their day is 0 to 6 days before today and count every region from 7 days on [domain: 0, 6, 7 and 60 days, UTC]; for a change that only removes regions they are always counted; for a refresh never.
  - promises: P8
  - tests P8: tests.unit.application.roadmap.test_road_map_service::test_a_change_that_adds_a_region_counts_the_kept_downloads_while_the_service_still_has_their_day[seven days old]
- S98: Checked by unit cases.
  - promises: P8
  - tests P8: tests.unit.application.roadmap.test_road_map_service::test_a_change_that_adds_a_region_counts_the_kept_downloads_while_the_service_still_has_their_day[seven days old]
- S99: 10.
  - not-testable (challenge this): the number of the acceptance item
- S100: The page's sentence for `mixed_days` says that the regions could not all be had from the same day, that the current map is kept with its date, that the change is kept, and to press "Try again" in a while; it holds none of the words "mixed_days", "merge", "extract", "tileset" [domain: with and without a map date, with and without a kept change].
  - promises: P9
  - tests P9: tests.unit.application.roadmap.test_messages::test_an_update_whose_regions_were_not_all_of_one_day_says_so_and_keeps_the_current_map[with a kept change-with a map date]
- S101: Checked by a unit case.
  - promises: P9
  - tests P9: tests.unit.application.roadmap.test_messages::test_an_update_whose_regions_were_not_all_of_one_day_says_so_and_keeps_the_current_map[with a kept change-with a map date]
- S102: The sentences of all other codes are unchanged [domain: `FAILURE_CODES` of the base]: compare them with the base and show the comparison.
  - promises: P10
  - tests P10: tests.unit.application.roadmap.test_messages::test_every_failure_code_is_told_in_plain_words_with_the_previous_map_and_the_kept_change
- S103: 11.
  - not-testable (challenge this): the number of the acceptance item
- S104: The part of the script that finds the day works against the real service: run it read-only on this Mac with HEAD requests only, for `europe/italy-latest`, `europe/italy/italy-latest`, `europe/france/rhone-alpes-latest` and `north-america/us/utah-latest`, and put the output in the closing record.
  - not-testable (challenge this): a read-only run against the real service on this Mac, recorded as a command with its output, not as a test
- S105: Nothing is downloaded.
  - not-testable (challenge this): the same read-only run downloads nothing; shown by the curl options it uses
- S106: 12.
  - not-testable (challenge this): the number of the acceptance item
- S107: `test_an_unknown_objective_is_refused...` does not generate a known goal [domain: the goals the product names]: the set it leaves out is read from the product's own goals, not typed again, so that a fourth goal does not break it.
  - not-testable (challenge this): the defect is in the test's own generator; no test observes what another test generates
- S108: Checked by an explicit example of the case and by a run with 2000 examples.
  - not-testable (challenge this): evidence is a recorded run of 2000 examples, not a test of its own
- S109: 13.
  - not-testable (challenge this): the number of the acceptance item
- S110: `tests/deploy`, `tests/ci`, `tests/unit`, `tests/integration`, `tests/contract`, ruff, mypy, import-linter pass on the candidate.
  - not-testable (challenge this): the verification commands of the delivery, recorded with their receipts
- S111: Name what was not run here (docker, shellcheck, browser cases): CI runs it.
  - not-testable (challenge this): a list of what this machine cannot run, recorded in the closing record
- S112: 14.
  - not-testable (challenge this): the number of the acceptance item
- S113: The documents of the delivery say what the product does now, in Simplified Technical English; no text still says that an update can fail because of midnight.
  - not-testable (challenge this): documents are read, never pinned by a test (nw-test-design-mandates 3.7)

## Edge matrix

- I1.empty: a region list with no line at all => refused before anything runs, nothing changed | self-probe: not probed | pre-feature not probed
- I1.unknown: the service leads a region to a name that carries no day => code mixed_days, the current map keeps serving | self-probe: not probed | pre-feature not probed
- I1.malformed: the service answers an address on another host, or one with no day in its name => read by the fixed pattern only, code mixed_days, nothing evaluated | self-probe: not probed | pre-feature not probed
- I1.dependency-gone: the service answers nothing at all => code download, the current map keeps serving | self-probe: not probed | pre-feature not probed
- I1.repeated: the same update run twice the same day => the second takes the next free tileset name and asks the service for the day again | self-probe: not probed | pre-feature not probed
- I1.concurrent: another deploy or tiles run holds the lock => exit 75, nothing logged, no request to the service | self-probe: not probed | pre-feature not probed
- I1.crash: the run is cut off between the question about the day and the download => the guard starts the old engine again, extracts/.new goes, the kept downloads stay | self-probe: not probed | pre-feature not probed
- I2.empty: no note at all in the changes folder => nothing kept, the download figure counts every region | self-probe: not probed | pre-feature not probed
- I2.unknown: a note naming a region the map does not hold => that key is simply not among the chosen regions | self-probe: not probed | pre-feature not probed
- I2.malformed: a note whose day is not a day (kept_day=270199) => nothing kept, every region counted | self-probe: not probed | pre-feature not probed
- I2.dependency-gone: the changes folder cannot be read => nothing kept and no speed, the figures still answer | self-probe: not probed | pre-feature not probed
- I2.repeated: Review asked twice for the same change => the same figures, nothing written | self-probe: not probed | pre-feature not probed
- I2.concurrent: the refresh writes the note while Review reads it => the note is renamed into place, so a read sees the whole old or the whole new note | self-probe: not probed | pre-feature not probed
- I2.crash: n/a (challenge this): Review writes nothing, so there is nothing half done to recover
- I3.empty: a failure with no code at all => the generic sentence, no code name shown | self-probe: not probed | pre-feature not probed
- I3.unknown: a code the table does not know => the generic sentence, the code itself never shown | self-probe: not probed | pre-feature not probed
- I3.malformed: n/a (challenge this): the code is read against a fixed pattern before it reaches the sentence table
- I3.dependency-gone: no map date to show => the sentence says the previous map is back without a date | self-probe: not probed | pre-feature not probed
- I3.repeated: the same code asked twice => the same sentence, the page holds no state | self-probe: not probed | pre-feature not probed
- I3.concurrent: n/a (challenge this): the sentence is a pure function of the code and its numbers
- I3.crash: n/a (challenge this): nothing is written while the sentence is built
- I4.empty: an empty note file => nothing kept, no speed | self-probe: not probed | pre-feature not probed
- I4.unknown: a line the planner does not know => nothing kept, no speed (the note is read strictly) | self-probe: not probed | pre-feature not probed
- I4.malformed: a day of 5 or 7 digits, or a key with .. in it => nothing kept | self-probe: not probed | pre-feature not probed
- I4.dependency-gone: the note is a symbolic link or over 4 KB => not read at all, nothing kept | self-probe: not probed | pre-feature not probed
- I4.repeated: the refresh notes its kept regions twice => each call replaces its own part and carries the other | self-probe: not probed | pre-feature not probed
- I4.concurrent: the planner reads while the refresh writes => the note is moved into place, never written in halves | self-probe: not probed | pre-feature not probed
- I4.crash: the refresh stops after the switch, before the note => the kept downloads are there with their day, the note is the older one: nothing is kept until the next rebuild | self-probe: not probed | pre-feature not probed

## Definition of done

- SC1 (P1): not-held (no held self-probe case)
  - GIVEN a list of 3 regions and a service whose files are of the day "270131"
  - WHEN the update runs
  - THEN the 3 addresses it downloads all end in "-270131.osm.pbf" and none in "-latest.osm.pbf"
  - test: tests.deploy.test_tiles_refresh_same_day::test_every_region_of_an_update_is_downloaded_from_the_address_of_one_and_the_same_day[three regions]
- SC2 (P1): not-held (no held self-probe case)
  - GIVEN no region list, so the 8 default extracts, and the day "270131"
  - WHEN the update runs
  - THEN all 8 addresses it downloads carry "-270131"
  - test: tests.deploy.test_tiles_refresh_same_day::test_the_eight_regions_of_a_map_refresh_are_downloaded_from_the_addresses_of_one_day
- SC3 (P2): not-held (no held self-probe case)
  - GIVEN 3 regions of which 1 already leads to day "270131" while the others lead to "270130"
  - WHEN the update runs
  - THEN every one of the 3 is downloaded of "270130"
  - test: tests.deploy.test_tiles_refresh_same_day::test_a_region_the_service_has_already_published_again_is_taken_of_the_day_the_others_have[in the middle]
- SC4 (P2): not-held (no held self-probe case)
  - GIVEN a list of 2 regions
  - WHEN the update runs
  - THEN the service is asked with HEAD requests only, all of them before the first download, and 0 files are fetched for the answer
  - test: tests.deploy.test_tiles_refresh_same_day::test_the_day_is_asked_for_with_head_requests_through_the_one_service_that_may_reach_the_internet
- SC5 (P3): not-held (no held self-probe case)
  - GIVEN 1 of 2 regions has no file of the day the other leads to
  - WHEN the update runs
  - THEN it ends with code "mixed_days", nothing was merged, the engine was not stopped and routing.env still names "20261101"
  - test: tests.deploy.test_tiles_refresh_same_day::test_an_update_that_cannot_have_one_day_for_every_region_stops_and_keeps_the_current_map[no file of the day]
- SC6 (P3): not-held (no held self-probe case)
  - GIVEN the service leads 1 region to a name that carries no day
  - WHEN the update runs
  - THEN it ends with code "mixed_days" and 0 regions are downloaded
  - test: tests.deploy.test_tiles_refresh_same_day::test_an_update_that_cannot_have_one_day_for_every_region_stops_and_keeps_the_current_map[a name without a day]
- SC7 (P3): not-held (no held self-probe case)
  - GIVEN the dated file of 1 region answers "404" while the download runs
  - WHEN the update runs
  - THEN it ends with code "mixed_days", nothing was merged and the kept downloads are empty
  - test: tests.deploy.test_tiles_refresh_same_day::test_an_update_that_cannot_have_one_day_for_every_region_stops_and_keeps_the_current_map[the file goes while downloading]
- SC8 (P4): not-held (no held self-probe case)
  - GIVEN a service that answers none of the 2 HEAD requests
  - WHEN the update runs
  - THEN it ends with code "download" and routing.env still names "20261101"
  - test: tests.deploy.test_tiles_refresh_same_day::test_a_service_that_does_not_answer_at_all_stops_the_update_as_a_download_that_failed
- SC9 (P5): not-held (no held self-probe case)
  - GIVEN kept downloads of 2 regions recording the day "270130" and 1 region added
  - WHEN the change runs
  - THEN only the added region is downloaded, from "-270130.osm.pbf", and the note of the step says 400000000 bytes
  - test: tests.deploy.test_tiles_refresh_same_day::test_a_change_downloads_only_the_region_it_adds_of_the_day_the_kept_downloads_hold
- SC10 (P8): not-held (no held self-probe case)
  - GIVEN a note of 2 kept regions whose day is 60 days before today
  - WHEN Review is asked for a change that only removes 1 region
  - THEN the figure is 0 bytes and 17 minutes
  - test: tests.unit.application.roadmap.test_road_map_service::test_a_change_that_only_removes_a_region_downloads_nothing_whatever_the_age_of_the_kept_day[sixty days old]
- SC11 (P6): not-held (no held self-probe case)
  - GIVEN kept records holding 2 different days and 1 region added
  - WHEN the change runs
  - THEN all 3 regions are downloaded of the day "270131" and the step says 2900000000 bytes
  - test: tests.deploy.test_tiles_refresh_same_day::test_a_change_whose_kept_downloads_do_not_hold_one_day_downloads_every_region_of_one_fresh_day[days differ]
- SC12 (P6): not-held (no held self-probe case)
  - GIVEN 30 GB free and kept downloads the change cannot use again
  - WHEN the change runs
  - THEN it is refused with "need 35 GB" and 0 regions are downloaded
  - test: tests.deploy.test_tiles_refresh_same_day::test_the_disk_a_change_needs_counts_every_region_it_will_really_download
- SC13 (P7): not-held (no held self-probe case)
  - GIVEN a rebuild of 2 regions that ends well on the day "270131"
  - WHEN it finishes
  - THEN each kept record holds "day=270131" and the note holds "kept_day=270131" beside the speed line
  - test: tests.deploy.test_tiles_refresh_same_day::test_each_kept_download_holds_the_day_of_its_map_data_and_the_note_tells_it_to_the_planner
- SC14 (P8): not-held (no held self-probe case)
  - GIVEN a note of 2 kept regions whose day is 7 days before today
  - WHEN Review is asked for a change that adds 1 region
  - THEN the figure is 3900000000 bytes and 95 minutes
  - test: tests.unit.application.roadmap.test_road_map_service::test_a_change_that_adds_a_region_counts_the_kept_downloads_while_the_service_still_has_their_day[seven days old]
- SC15 (P8): not-held (no held self-probe case)
  - GIVEN the same note whose day is 6 days before today
  - WHEN Review is asked for the same change
  - THEN the figure is 400000000 bytes and 37 minutes
  - test: tests.unit.application.roadmap.test_road_map_service::test_a_change_that_adds_a_region_counts_the_kept_downloads_while_the_service_still_has_their_day[six days old]
- SC16 (P9): not-held (no held self-probe case)
  - GIVEN a rebuild that ended with the code "mixed_days", a map of 26 November 2026 and a change kept
  - WHEN the page shows the result
  - THEN the sentence names the "same day", says "The previous road map is back (map data 26 November 2026)" and asks to press "Try again" in a while
  - test: tests.unit.application.roadmap.test_messages::test_an_update_whose_regions_were_not_all_of_one_day_says_so_and_keeps_the_current_map[with a kept change-with a map date]
- SC17 (P10): not-held (no held self-probe case)
  - GIVEN the 17 failure codes of the planner
  - WHEN each sentence is built
  - THEN the 17 sentences differ from each other and the 16 of the base read word for word as before
  - test: tests.unit.application.roadmap.test_messages::test_every_failure_code_is_told_in_plain_words_with_the_previous_map_and_the_kept_change

## Questions for the owner

- S4: May the pairs sent to the download carry the dated address while the record and the request keep the -latest one?
  - existing behaviour: tiles-refresh.sh builds its download pairs from the -latest addresses of EXTRACTS and of the regions file, and nothing asks the service for a day
  - status: ANSWERED
  - answer: the download pairs carry the dated address of the day, while the regions file, the pbf_url of the map record and the address= of a kept record keep the -latest address, exactly as S61 asks.
- S15: May that test be changed to pin the dated addresses of one day?
  - existing behaviour: test_each_region_is_downloaded_on_its_own_with_its_border_fetched_first pins the -latest addresses as the pairs of the download run
  - status: ANSWERED
  - answer: the owner is absent; the request's own sentences outrank the pinned test, so test_each_region_is_downloaded_on_its_own_with_its_border_fetched_first now pins the dated addresses of one day.
- S36: May the preflight make those two folders before it asks the service, so that the day is found before the download?
  - existing behaviour: the preflight is read-only today, while valhalla-fetch mounts the subpaths build/ and road-map-meta/ of the volume, which must exist before the container runs
  - status: ANSWERED
  - answer: the preflight makes build/ and road-map-meta/ in the volume before it asks the service (one short container run, make-mounts), because valhalla-fetch cannot run without those mount points; the download step empties them again, so nothing of an older run reaches the new map.
- S46: May a 404 on an extract become mixed_days while a 404 on a border keeps region_missing?
  - existing behaviour: a 404 during the download of a regions-file run is reported as region_missing today (the '(one of: ...)' line of the fetch failure), so a dated file that is gone would read as a missing border
  - status: ANSWERED
  - answer: a 404 on an extract becomes mixed_days (the dated file went while the download ran) and a 404 on a border keeps region_missing, as D582 asks; the old '(one of: ...)' line goes.
- S57: May the question about the day run before the disk check, so that the check counts what will really be downloaded?
  - existing behaviour: the disk check sits in the preflight before any container runs, and test_the_disk_needed_is_the_larger_of_25_gb_and_3_9_times_the_download asserts that a disk refusal makes no compose call at all
  - status: ANSWERED
  - answer: the day is asked for before the disk check, so the check and download_total_bytes count what will really be downloaded (D584); the disk test now asserts that nothing but the question about the day ran before the refusal.

## Observed side effects (git, BASE to HEAD)

- M deploy/scripts/lib.sh (+48 -6 lines)
- M deploy/scripts/tiles-refresh.sh (+242 -34 lines)
- A docs/evolution/2026-12-28-copy-a-trip.md (+18 -0 lines)
- A docs/evolution/2026-12-29-same-day-map-update.md (+36 -0 lines)
- M docs/evolution/README.md (+2 -0 lines)
- A docs/feature/same-day-map-update/nwexpress/REQUEST.md (+93 -0 lines)
- A docs/feature/same-day-map-update/request-t-1301.md (+82 -0 lines)
- M docs/operations.md (+10 -3 lines)
- M docs/product/architecture/adr-020-road-map-regions-chosen-in-the-app.md (+2 -0 lines)
- M docs/user-guide.md (+10 -6 lines)
- M src/overland_planner/adapters/roadmap/change_queue.py (+22 -4 lines)
- M src/overland_planner/application/ports/road_map_changes.py (+6 -4 lines)
- M src/overland_planner/application/roadmap/messages.py (+6 -2 lines)
- M src/overland_planner/application/roadmap/service.py (+31 -11 lines)
- A src/overland_planner/domain/roadmap/data_day.py (+21 -0 lines)
- M src/overland_planner/domain/roadmap/region_choice.py (+20 -10 lines)
- M tests/acceptance/overland_route_planner_mvp/steps/road_map_script_steps.py (+26 -10 lines)
- M tests/acceptance/overland_route_planner_mvp/steps/road_map_workflow_steps.py (+25 -9 lines)
- M tests/deploy/conftest.py (+22 -1 lines)
- M tests/deploy/shims/_shim.py (+46 -0 lines)
- M tests/deploy/test_tiles_refresh_regions.py (+31 -19 lines)
- A tests/deploy/test_tiles_refresh_same_day.py (+360 -0 lines)
- M tests/deploy/test_tiles_refresh_script.py (+29 -7 lines)
- M tests/unit/adapters/roadmap/test_change_queue.py (+35 -5 lines)
- M tests/unit/application/catalog/test_project_service.py (+5 -2 lines)
- M tests/unit/application/roadmap/test_messages.py (+30 -3 lines)
- M tests/unit/application/roadmap/test_road_map_service.py (+59 -4 lines)
- M tests/unit/domain/roadmap/test_region_choice.py (+16 -8 lines)

## Commits (git log, BASE to HEAD)

- 04cf5c2c test(catalog): the weekly test of an unknown plan goal reads the goals from the planner
- 4d70db42 feat(roadmap): every region of a map update comes from the same day
- 0279a160 docs: one day of map data, in the guide, the runbook and ADR-020
- 87e33ff7 test(deploy): the offline refresh cases wait one second, not five and fifteen
- 19c76731 fix(roadmap): the day of an update reaches the note, and only curl's words name a 404
- 5ae1c9fc fix(roadmap): an update stopped over the day keeps the map the owner has

## Review

- candidate frozen: commit:19c767316bb9b2b3ddf3f5bffe29f5b97fcc7443 (recorded 2026-12-29T14:31:53+00:00)
- candidate frozen: commit:5ae1c9fc624459d69c21784cae68e1206f8d2383 (recorded 2026-12-29T15:04:24+00:00)
- verdict: rejected by independent-reviewer for commit:19c767316bb9b2b3ddf3f5bffe29f5b97fcc7443 (recorded 2026-12-29T14:51:48+00:00); it holds for that identity only
- verdict: accepted by independent-reviewer for commit:5ae1c9fc624459d69c21784cae68e1206f8d2383 (recorded 2026-12-29T15:09:33+00:00); it holds for that identity only
- unverified: OBL-CRAFT-2 (not-judged: The express journal records the one final green run of the craft step (argv and exit 0) and no per-delta fail-fast diagnosis, for round 1 or for this correction, so whether each coherent delta was diagnosed with one call cannot be judged from candidate-bound evidence.); it blocks nothing and is not a yes
- unverified: EVID-3 (not-judged: The closing record the Request owes (the tier of each new test, one line per item not verified) does not exist yet and cannot: the host reports that the tool refuses a handoff before a verdict is recorded, so the executor writes it after this close and the host checks it before the merge. The reviewer therefore has no claimed population to compare with the raw evidence. For the record, from the reviewer own runs: every deploy case of this feature is the integration tier (R3, R13: slowest 3.82 s, none under 10 ms) and the new planner cases are the unit tier (R12: 105 cases in 1.37 s).); it blocks nothing and is not a yes
- unverified: EVID-12 (not-judged: No summary or handoff exists yet for the same ordering reason (the tool refuses a handoff before a verdict, as the host reports), so whether each guarantee names its support and the not-verified list is accurate and complete cannot be judged now. What the reviewer did not verify itself is listed in observation R8.); it blocks nothing and is not a yes

- handoff claims: 10 of 13 checked sentences are not backed by the diff and are left out of the summary
## 6. oracle: Frame the work and write the oracle (revision 4)

- **request**:
  - docs/feature/same-day-map-update/request-t-1301.md
- **promises**:
  - P1: Every .osm.pbf address an update downloads carries one and the same data day, and none of them is the moving -latest address.
  - P2: The day of an update is found once before anything is downloaded, by asking each region's -latest address where it leads, and it is the oldest of the days those addresses lead to.
  - P3: When no single day can be had for every region, the update stops with the code mixed_days before the merge and before the routing engine is stopped, and the map that serves, its pointers and the kept downloads stay as they were.
  - P4: When the service does not answer at all while the day is looked for, the update stops with the code download and leaves the same state behind.
  - P5: A change of regions uses its kept downloads again only when they all record the same day and every region it downloads still has its file of that day; it then downloads those regions of that day, and a change that only removes regions downloads nothing and asks the service nothing.
  - P6: Otherwise every region is downloaded of one fresh day, and the disk check and the download total count the whole list of regions.
  - P7: After a rebuild that ended well each kept download records the day of its map data, and the refresh's note tells that day to the planner beside the speed it measured.
  - P8: The planner counts the kept downloads for a change that adds a region only while their day is at most 6 days before today, always for a change that only removes regions, and never for a refresh.
  - P9: The page tells the owner in plain words that the regions could not all be had of one day, that his current map is kept with its date, that his change is kept and that he can try again in a while.
  - P10: The sentence of every other failure code stays exactly as it is.
- **sentence_map**:
  - S1 => not-testable: the card number names the request, it promises nothing
  - S2 => P1,P3
  - S3 => P1
  - S4 => P1,P2
  - S5 => P9
  - S6 => P5
  - S7 => not-testable: a heading over the facts read from the service
  - S8 => P2
  - S9 => P2
  - S10 => P2
  - S11 => not-testable: a fact of the service (Last-Modified is one day after the name), used to keep the map date as it is
  - S12 => P8
  - S13 => P1
  - S14 => not-testable: a heading over what was observed on the base
  - S15 => P1
  - S16 => P9
  - S17 => P9
  - S18 => P9
  - S19 => P10
  - S20 => not-testable: the weekly run's failure is the reason for the test correction; no test can observe what a generator did not generate
  - S21 => not-testable: the generator leaves out two of the three goals; the correction is in the test itself, shown by a run of 2000 examples
  - S22 => not-testable: the planner already refuses every unknown goal, so no production promise follows
  - S23 => P1,P2
  - S24 => P8,P9
  - S25 => not-testable: a rule about the commit, kept by committing the corrected test on its own as test:
  - S26 => not-testable: documents are read, never pinned by a test (nw-test-design-mandates 3.7)
  - S27 => not-testable: a rule about what not to touch, kept by leaving roadmap.md out of the change
  - S28 => P1,P3,P9
  - S29 => not-testable: the route and the size of the delivery
  - S30 => not-testable: a rule for the executor, no deploy and no push
  - S31 => not-testable: the host pushes and merges
  - S32 => not-testable: a heading over the host decisions
  - S33 => not-testable: the number of the decision
  - S34 => P2
  - S35 => P2
  - S36 => P1,P3
  - S37 => P1
  - S38 => P1
  - S39 => not-testable: the number of the decision
  - S40 => P5
  - S41 => P6
  - S42 => P7
  - S43 => P6
  - S44 => P5
  - S45 => not-testable: the number of the decision
  - S46 => P3
  - S47 => P4
  - S48 => P3
  - S49 => not-testable: the number of the decision
  - S50 => P8
  - S51 => P7
  - S52 => P8
  - S53 => P8
  - S54 => P8
  - S55 => P8
  - S56 => not-testable: the number of the decision
  - S57 => P6
  - S58 => P2
  - S59 => not-testable: no dependency is added; checked by reading the change and the container scripts
  - S60 => P2
  - S61 => P7
  - S62 => P3
  - S63 => not-testable: nothing read from outside is evaluated; checked by reading the scripts
  - S64 => not-testable: no setting, screen or schema change; checked by reading the change
  - S65 => P9
  - S66 => not-testable: a limit of this machine, kept by running no heavy job
  - S67 => not-testable: a limit of this machine; the offline shims stand for docker and flock
  - S68 => not-testable: a rule for the executor about temporary folders
  - S69 => not-testable: a rule for the executor about mutation testing
  - S70 => not-testable: the number of the acceptance item
  - S71 => P1
  - S72 => P1
  - S73 => not-testable: the number of the acceptance item
  - S74 => P2
  - S75 => P2
  - S76 => not-testable: the number of the acceptance item
  - S77 => P3
  - S78 => P3
  - S79 => not-testable: the number of the acceptance item
  - S80 => P4
  - S81 => P4
  - S82 => not-testable: the number of the acceptance item
  - S83 => P5
  - S84 => P5
  - S85 => not-testable: the number of the acceptance item
  - S86 => P6
  - S87 => P6
  - S88 => P6
  - S89 => not-testable: the number of the acceptance item
  - S90 => P5
  - S91 => P5
  - S92 => not-testable: the number of the acceptance item
  - S93 => P7
  - S94 => P7
  - S95 => P7
  - S96 => not-testable: the number of the acceptance item
  - S97 => P8
  - S98 => P8
  - S99 => not-testable: the number of the acceptance item
  - S100 => P9
  - S101 => P9
  - S102 => P10
  - S103 => not-testable: the number of the acceptance item
  - S104 => not-testable: a read-only run against the real service on this Mac, recorded as a command with its output, not as a test
  - S105 => not-testable: the same read-only run downloads nothing; shown by the curl options it uses
  - S106 => not-testable: the number of the acceptance item
  - S107 => not-testable: the defect is in the test's own generator; no test observes what another test generates
  - S108 => not-testable: evidence is a recorded run of 2000 examples, not a test of its own
  - S109 => not-testable: the number of the acceptance item
  - S110 => not-testable: the verification commands of the delivery, recorded with their receipts
  - S111 => not-testable: a list of what this machine cannot run, recorded in the closing record
  - S112 => not-testable: the number of the acceptance item
  - S113 => not-testable: documents are read, never pinned by a test (nw-test-design-mandates 3.7)
- **scenarios**:
  - SC1 | P1 | GIVEN a list of 3 regions and a service whose files are of the day "270131" | WHEN the update runs | THEN the 3 addresses it downloads all end in "-270131.osm.pbf" and none in "-latest.osm.pbf"
  - SC2 | P1 | GIVEN no region list, so the 8 default extracts, and the day "270131" | WHEN the update runs | THEN all 8 addresses it downloads carry "-270131"
  - SC3 | P2 | GIVEN 3 regions of which 1 already leads to day "270131" while the others lead to "270130" | WHEN the update runs | THEN every one of the 3 is downloaded of "270130"
  - SC4 | P2 | GIVEN a list of 2 regions | WHEN the update runs | THEN the service is asked with HEAD requests only, all of them before the first download, and 0 files are fetched for the answer
  - SC5 | P3 | GIVEN 1 of 2 regions has no file of the day the other leads to | WHEN the update runs | THEN it ends with code "mixed_days", nothing was merged, the engine was not stopped and routing.env still names "20261101"
  - SC6 | P3 | GIVEN the service leads 1 region to a name that carries no day | WHEN the update runs | THEN it ends with code "mixed_days" and 0 regions are downloaded
  - SC7 | P3 | GIVEN the dated file of 1 region answers "404" while the download runs | WHEN the update runs | THEN it ends with code "mixed_days", nothing was merged and the kept downloads are empty
  - SC8 | P4 | GIVEN a service that answers none of the 2 HEAD requests | WHEN the update runs | THEN it ends with code "download" and routing.env still names "20261101"
  - SC9 | P5 | GIVEN kept downloads of 2 regions recording the day "270130" and 1 region added | WHEN the change runs | THEN only the added region is downloaded, from "-270130.osm.pbf", and the note of the step says 400000000 bytes
  - SC10 | P8 | GIVEN a note of 2 kept regions whose day is 60 days before today | WHEN Review is asked for a change that only removes 1 region | THEN the figure is 0 bytes and 17 minutes
  - SC11 | P6 | GIVEN kept records holding 2 different days and 1 region added | WHEN the change runs | THEN all 3 regions are downloaded of the day "270131" and the step says 2900000000 bytes
  - SC12 | P6 | GIVEN 30 GB free and kept downloads the change cannot use again | WHEN the change runs | THEN it is refused with "need 35 GB" and 0 regions are downloaded
  - SC13 | P7 | GIVEN a rebuild of 2 regions that ends well on the day "270131" | WHEN it finishes | THEN each kept record holds "day=270131" and the note holds "kept_day=270131" beside the speed line
  - SC14 | P8 | GIVEN a note of 2 kept regions whose day is 7 days before today | WHEN Review is asked for a change that adds 1 region | THEN the figure is 3900000000 bytes and 95 minutes
  - SC15 | P8 | GIVEN the same note whose day is 6 days before today | WHEN Review is asked for the same change | THEN the figure is 400000000 bytes and 37 minutes
  - SC16 | P9 | GIVEN a rebuild that ended with the code "mixed_days", a map of 26 November 2026 and a change kept | WHEN the page shows the result | THEN the sentence names the "same day", says "The previous road map is back (map data 26 November 2026)" and asks to press "Try again" in a while
  - SC17 | P10 | GIVEN the 17 failure codes of the planner | WHEN each sentence is built | THEN the 17 sentences differ from each other and the 16 of the base read word for word as before
- **conflicts**:
  - S1 | NONE | a heading, a number or a rule for the executor: nothing in the code can contradict it
  - S7 | NONE | a heading, a number or a rule for the executor: nothing in the code can contradict it
  - S14 | NONE | a heading, a number or a rule for the executor: nothing in the code can contradict it
  - S29 | NONE | a heading, a number or a rule for the executor: nothing in the code can contradict it
  - S30 | NONE | a heading, a number or a rule for the executor: nothing in the code can contradict it
  - S31 | NONE | a heading, a number or a rule for the executor: nothing in the code can contradict it
  - S32 | NONE | a heading, a number or a rule for the executor: nothing in the code can contradict it
  - S33 | NONE | a heading, a number or a rule for the executor: nothing in the code can contradict it
  - S39 | NONE | a heading, a number or a rule for the executor: nothing in the code can contradict it
  - S45 | NONE | a heading, a number or a rule for the executor: nothing in the code can contradict it
  - S49 | NONE | a heading, a number or a rule for the executor: nothing in the code can contradict it
  - S56 | NONE | a heading, a number or a rule for the executor: nothing in the code can contradict it
  - S70 | NONE | a heading, a number or a rule for the executor: nothing in the code can contradict it
  - S73 | NONE | a heading, a number or a rule for the executor: nothing in the code can contradict it
  - S76 | NONE | a heading, a number or a rule for the executor: nothing in the code can contradict it
  - S79 | NONE | a heading, a number or a rule for the executor: nothing in the code can contradict it
  - S82 | NONE | a heading, a number or a rule for the executor: nothing in the code can contradict it
  - S85 | NONE | a heading, a number or a rule for the executor: nothing in the code can contradict it
  - S89 | NONE | a heading, a number or a rule for the executor: nothing in the code can contradict it
  - S92 | NONE | a heading, a number or a rule for the executor: nothing in the code can contradict it
  - S96 | NONE | a heading, a number or a rule for the executor: nothing in the code can contradict it
  - S99 | NONE | a heading, a number or a rule for the executor: nothing in the code can contradict it
  - S103 | NONE | a heading, a number or a rule for the executor: nothing in the code can contradict it
  - S106 | NONE | a heading, a number or a rule for the executor: nothing in the code can contradict it
  - S109 | NONE | a heading, a number or a rule for the executor: nothing in the code can contradict it
  - S112 | NONE | a heading, a number or a rule for the executor: nothing in the code can contradict it
  - S2 | NONE | a fact of the service or of the failed run of 2026-12-24, checked against tiles-refresh.sh, which indeed downloads each -latest address one after the other
  - S3 | NONE | a fact of the service or of the failed run of 2026-12-24, checked against tiles-refresh.sh, which indeed downloads each -latest address one after the other
  - S5 | NONE | a fact of the service or of the failed run of 2026-12-24, checked against tiles-refresh.sh, which indeed downloads each -latest address one after the other
  - S8 | NONE | a fact of the service or of the failed run of 2026-12-24, checked against tiles-refresh.sh, which indeed downloads each -latest address one after the other
  - S9 | NONE | a fact of the service or of the failed run of 2026-12-24, checked against tiles-refresh.sh, which indeed downloads each -latest address one after the other
  - S10 | NONE | a fact of the service or of the failed run of 2026-12-24, checked against tiles-refresh.sh, which indeed downloads each -latest address one after the other
  - S11 | NONE | a fact of the service or of the failed run of 2026-12-24, checked against tiles-refresh.sh, which indeed downloads each -latest address one after the other
  - S12 | NONE | a fact of the service or of the failed run of 2026-12-24, checked against tiles-refresh.sh, which indeed downloads each -latest address one after the other
  - S13 | NONE | a fact of the service or of the failed run of 2026-12-24, checked against tiles-refresh.sh, which indeed downloads each -latest address one after the other
  - S4 | CONFLICT | tiles-refresh.sh builds its download pairs from the -latest addresses of EXTRACTS and of the regions file, and nothing asks the service for a day | May the pairs sent to the download carry the dated address while the record and the request keep the -latest one?
  - S6 | NONE | checked find_kept and KEPT_SH of tiles-refresh.sh: a kept download is used again on its address and size alone, of whatever day
  - S15 | CONFLICT | test_each_region_is_downloaded_on_its_own_with_its_border_fetched_first pins the -latest addresses as the pairs of the download run | May that test be changed to pin the dated addresses of one day?
  - S16 | NONE | checked messages.py: mixed_days is no row of the table, so the page shows the generic sentence of an unknown code
  - S17 | NONE | checked messages.py: mixed_days is no row of the table, so the page shows the generic sentence of an unknown code
  - S18 | NONE | checked messages.py: mixed_days is no row of the table, so the page shows the generic sentence of an unknown code
  - S19 | NONE | checked messages.py: only cancelled says 'Your current map is kept'; every other code says 'The previous road map is back'
  - S20 | NONE | checked objective.py and the test: the planner knows distance, time and corners, and the generator leaves out two of the three
  - S21 | NONE | checked objective.py and the test: the planner knows distance, time and corners, and the generator leaves out two of the three
  - S22 | NONE | checked objective.py and the test: the planner knows distance, time and corners, and the generator leaves out two of the three
  - S23 | NONE | checked tiles-refresh.sh and lib.sh: one data day is a new rule, nothing in them decides a day today
  - S24 | NONE | checked messages.py and service.py: the figure counts the kept regions with no day at all in the rule
  - S25 | NONE | the corrected weekly test touches no production file, so a test: commit holds it on its own
  - S26 | NONE | checked the named sections: they describe the midnight problem as it was, and ADR-020 ends at Amendment 4
  - S27 | NONE | docs/product/roadmap.md is outside the change
  - S28 | NONE | checked the refresh: regions of two days reach the merge, which fails after hours, and the page says only that they could not be merged
  - S34 | NONE | checked the download step: no request is made before it, so the day can be found before anything is downloaded
  - S35 | NONE | nothing in the base chooses between days
  - S36 | CONFLICT | the preflight is read-only today, while valhalla-fetch mounts the subpaths build/ and road-map-meta/ of the volume, which must exist before the container runs | May the preflight make those two folders before it asks the service, so that the day is found before the download?
  - S37 | NONE | the base downloads only -latest addresses
  - S38 | NONE | a download that crosses midnight is exactly what failed on 2026-12-24
  - S40 | NONE | checked find_kept: no day is recorded and none is compared
  - S41 | NONE | the base never downloads every region again for a change of regions
  - S42 | NONE | checked KEEP_SH: the record holds key, address, bytes and date, and no day
  - S43 | NONE | a record written before this delivery has no day line at all
  - S44 | NONE | checked the download step: a change that keeps every region still runs the fetch for default_speeds.json only
  - S46 | CONFLICT | a 404 during the download of a regions-file run is reported as region_missing today (the '(one of: ...)' line of the fetch failure), so a dated file that is gone would read as a missing border | May a 404 on an extract become mixed_days while a 404 on a border keeps region_missing?
  - S47 | NONE | checked fail_stage download: a fetch that fails without a 404 already reports download
  - S48 | NONE | checked the border branch: it names the region and reports region_missing
  - S50 | NONE | checked RegionChoice.download_bytes: Review counts the kept regions whatever their age
  - S51 | NONE | checked note_downloads of lib.sh: the note holds a speed line and kept lines, no day
  - S52 | NONE | checked service.py: no age and no clock take part in the figure
  - S53 | NONE | checked _downloads_of: a note without kept lines keeps nothing already
  - S54 | NONE | the rule needs no request to the service: the day comes from the note
  - S55 | NONE | checked _downloads_of: an older note of speed and kept lines is read strictly and keeps its speed
  - S57 | CONFLICT | the disk check sits in the preflight before any container runs, and test_the_disk_needed_is_the_larger_of_25_gb_and_3_9_times_the_download asserts that a disk refusal makes no compose call at all | May the question about the day run before the disk check, so that the check counts what will really be downloaded?
  - S58 | NONE | checked compose.yaml: valhalla-fetch is the only service on the egress network
  - S59 | NONE | curl inside the pinned debian image is what the download already uses
  - S60 | NONE | checked the download script: it fetches one pair after the other
  - S61 | NONE | checked region_record and KEEP_SH: both write the address of the regions file
  - S62 | NONE | checked usable_address: an address is already read by a fixed pattern and never evaluated
  - S63 | NONE | nothing in the scripts sources or evaluates what it reads
  - S64 | NONE | no setting, screen or request field takes part in this change
  - S65 | NONE | checked messages.py: every sentence is the planner's own, free of code names
  - S66 | NONE | a limit of this machine: the offline tests need no docker, and nothing heavy is run here
  - S67 | NONE | a limit of this machine: the offline tests need no docker, and nothing heavy is run here
  - S68 | NONE | a limit of this machine: the offline tests need no docker, and nothing heavy is run here
  - S69 | NONE | a limit of this machine: the offline tests need no docker, and nothing heavy is run here
  - S71 | NONE | checked the download pairs of both paths: they are the -latest addresses today
  - S72 | NONE | checked the download pairs of both paths: they are the -latest addresses today
  - S74 | NONE | nothing compares the days of two regions today
  - S75 | NONE | nothing compares the days of two regions today
  - S77 | NONE | checked the failure codes of the refresh: mixed_days is none of them
  - S78 | NONE | checked the failure codes of the refresh: mixed_days is none of them
  - S80 | NONE | checked fail_stage: a fetch that fails reports download already
  - S81 | NONE | checked fail_stage: a fetch that fails reports download already
  - S83 | NONE | checked find_kept and the download pairs: the added region is fetched from its -latest address
  - S84 | NONE | checked find_kept and the download pairs: the added region is fetched from its -latest address
  - S86 | NONE | checked the preflight: DOWNLOAD_BYTES and the disk need follow find_kept, which knows no day
  - S87 | NONE | checked the preflight: DOWNLOAD_BYTES and the disk need follow find_kept, which knows no day
  - S88 | NONE | checked the preflight: DOWNLOAD_BYTES and the disk need follow find_kept, which knows no day
  - S90 | NONE | checked the download step: a change that only removes regions downloads no extract today either
  - S91 | NONE | checked the download step: a change that only removes regions downloads no extract today either
  - S93 | NONE | checked KEEP_SH and note_downloads: the record and the note carry no day
  - S94 | NONE | checked KEEP_SH and note_downloads: the record and the note carry no day
  - S95 | NONE | checked KEEP_SH and note_downloads: the record and the note carry no day
  - S97 | NONE | checked ChangeSummary and RegionChoice: the figure knows the kept keys and no day
  - S98 | NONE | checked ChangeSummary and RegionChoice: the figure knows the kept keys and no day
  - S100 | NONE | checked messages.py: the table has 16 codes and no mixed_days row
  - S101 | NONE | checked messages.py: the table has 16 codes and no mixed_days row
  - S102 | NONE | checked messages.py: the table has 16 codes and no mixed_days row
  - S104 | NONE | the real service answers HEAD requests, as the facts of the request show
  - S105 | NONE | the real service answers HEAD requests, as the facts of the request show
  - S107 | NONE | checked the test: its filter leaves out distance and time only
  - S108 | NONE | checked the test: its filter leaves out distance and time only
  - S110 | NONE | the suites and the linters of the project are the ones the Makefile declares
  - S111 | NONE | the suites and the linters of the project are the ones the Makefile declares
  - S113 | NONE | checked the documents: they still describe the midnight problem as a known problem
- **decisions**:
  - S4: the download pairs carry the dated address of the day, while the regions file, the pbf_url of the map record and the address= of a kept record keep the -latest address, exactly as S61 asks.
  - S15: the owner is absent; the request's own sentences outrank the pinned test, so test_each_region_is_downloaded_on_its_own_with_its_border_fetched_first now pins the dated addresses of one day.
  - S36: the preflight makes build/ and road-map-meta/ in the volume before it asks the service (one short container run, make-mounts), because valhalla-fetch cannot run without those mount points; the download step empties them again, so nothing of an older run reaches the new map.
  - S46: a 404 on an extract becomes mixed_days (the dated file went while the download ran) and a 404 on a border keeps region_missing, as D582 asks; the old '(one of: ...)' line goes.
  - S57: the day is asked for before the disk check, so the check and download_total_bytes count what will really be downloaded (D584); the disk test now asserts that nothing but the question about the day ran before the refusal.
  - DEC1: a kept record without a day, or kept records of different days, keep nothing at all: every region is downloaded. D581 asks for all the kept ones to record the same day, and acceptance 6 asks for every region in both cases.
  - DEC2: the day of the kept downloads reaches the planner as kept_day=YYMMDD in downloads.txt and as day=YYMMDD in each kept record, beside the date= epoch that already carries the map date; the map date is left exactly as it is.
  - DEC3: the day is read as still served while it is at most 6 days before today, a day of today or later included (a planner clock behind the service is no reason to download everything).
  - DEC4: the planner keeps the port type KeptDownloads and gains a day beside the kept keys; the rule of the service's week lives in the domain (DataDay), and the figure of a change stays with its one owner, RegionChoice.
  - DEC5: on the Pi a change that only removes regions already downloads nothing on the base, so acceptance 7 is held by the guard test test_a_change_that_only_removes_regions_downloads_nothing_whatever_the_age_of_the_kept_day, which stays green; the red case of that rule is the planner figure (SC10).
- **mapping**:
  - P1 => tests.deploy.test_tiles_refresh_same_day::test_every_region_of_an_update_is_downloaded_from_the_address_of_one_and_the_same_day[three regions]
  - P2 => tests.deploy.test_tiles_refresh_same_day::test_a_region_the_service_has_already_published_again_is_taken_of_the_day_the_others_have[in the middle]
  - P3 => tests.deploy.test_tiles_refresh_same_day::test_an_update_that_cannot_have_one_day_for_every_region_stops_and_keeps_the_current_map[no file of the day]
  - P4 => tests.deploy.test_tiles_refresh_same_day::test_a_service_that_does_not_answer_at_all_stops_the_update_as_a_download_that_failed
  - P5 => tests.deploy.test_tiles_refresh_same_day::test_a_change_downloads_only_the_region_it_adds_of_the_day_the_kept_downloads_hold
  - P6 => tests.deploy.test_tiles_refresh_same_day::test_a_change_whose_kept_downloads_do_not_hold_one_day_downloads_every_region_of_one_fresh_day[days differ]
  - P7 => tests.deploy.test_tiles_refresh_same_day::test_each_kept_download_holds_the_day_of_its_map_data_and_the_note_tells_it_to_the_planner
  - P8 => tests.unit.application.roadmap.test_road_map_service::test_a_change_that_adds_a_region_counts_the_kept_downloads_while_the_service_still_has_their_day[seven days old]
  - P9 => tests.unit.application.roadmap.test_messages::test_an_update_whose_regions_were_not_all_of_one_day_says_so_and_keeps_the_current_map[with a kept change-with a map date]
  - P10 => tests.unit.application.roadmap.test_messages::test_every_failure_code_is_told_in_plain_words_with_the_previous_map_and_the_kept_change
- **covers_scenarios**:
  - SC1 => tests.deploy.test_tiles_refresh_same_day::test_every_region_of_an_update_is_downloaded_from_the_address_of_one_and_the_same_day[three regions]
  - SC2 => tests.deploy.test_tiles_refresh_same_day::test_the_eight_regions_of_a_map_refresh_are_downloaded_from_the_addresses_of_one_day
  - SC3 => tests.deploy.test_tiles_refresh_same_day::test_a_region_the_service_has_already_published_again_is_taken_of_the_day_the_others_have[in the middle]
  - SC4 => tests.deploy.test_tiles_refresh_same_day::test_the_day_is_asked_for_with_head_requests_through_the_one_service_that_may_reach_the_internet
  - SC5 => tests.deploy.test_tiles_refresh_same_day::test_an_update_that_cannot_have_one_day_for_every_region_stops_and_keeps_the_current_map[no file of the day]
  - SC6 => tests.deploy.test_tiles_refresh_same_day::test_an_update_that_cannot_have_one_day_for_every_region_stops_and_keeps_the_current_map[a name without a day]
  - SC7 => tests.deploy.test_tiles_refresh_same_day::test_an_update_that_cannot_have_one_day_for_every_region_stops_and_keeps_the_current_map[the file goes while downloading]
  - SC8 => tests.deploy.test_tiles_refresh_same_day::test_a_service_that_does_not_answer_at_all_stops_the_update_as_a_download_that_failed
  - SC9 => tests.deploy.test_tiles_refresh_same_day::test_a_change_downloads_only_the_region_it_adds_of_the_day_the_kept_downloads_hold
  - SC10 => tests.unit.application.roadmap.test_road_map_service::test_a_change_that_only_removes_a_region_downloads_nothing_whatever_the_age_of_the_kept_day[sixty days old]
  - SC11 => tests.deploy.test_tiles_refresh_same_day::test_a_change_whose_kept_downloads_do_not_hold_one_day_downloads_every_region_of_one_fresh_day[days differ]
  - SC12 => tests.deploy.test_tiles_refresh_same_day::test_the_disk_a_change_needs_counts_every_region_it_will_really_download
  - SC13 => tests.deploy.test_tiles_refresh_same_day::test_each_kept_download_holds_the_day_of_its_map_data_and_the_note_tells_it_to_the_planner
  - SC14 => tests.unit.application.roadmap.test_road_map_service::test_a_change_that_adds_a_region_counts_the_kept_downloads_while_the_service_still_has_their_day[seven days old]
  - SC15 => tests.unit.application.roadmap.test_road_map_service::test_a_change_that_adds_a_region_counts_the_kept_downloads_while_the_service_still_has_their_day[six days old]
  - SC16 => tests.unit.application.roadmap.test_messages::test_an_update_whose_regions_were_not_all_of_one_day_says_so_and_keeps_the_current_map[with a kept change-with a map date]
  - SC17 => tests.unit.application.roadmap.test_messages::test_every_failure_code_is_told_in_plain_words_with_the_previous_map_and_the_kept_change
- **predictions**:
  - PR1 => base differs
  - PR2 => base differs
  - PR3 => base held
- **interfaces**:
  - I1: bash scripts/tiles-refresh.sh in the install directory of the Pi, with a region list (REGIONS_FILE, the helper's change or refresh) or without one (the eight default extracts)
  - I2: the Road map screen of the planner through RoadMapService: the figures of Review and of the change being applied
  - I3: the sentence the Road map screen shows for a rebuild that did not finish
  - I4: downloads.txt of the changes folder, written by the refresh and read by the planner
- **matrix**:
  - I1.empty => a region list with no line at all => refused before anything runs, nothing changed
  - I1.unknown => the service leads a region to a name that carries no day => code mixed_days, the current map keeps serving
  - I1.malformed => the service answers an address on another host, or one with no day in its name => read by the fixed pattern only, code mixed_days, nothing evaluated
  - I1.dependency-gone => the service answers nothing at all => code download, the current map keeps serving
  - I1.repeated => the same update run twice the same day => the second takes the next free tileset name and asks the service for the day again
  - I1.concurrent => another deploy or tiles run holds the lock => exit 75, nothing logged, no request to the service
  - I1.crash => the run is cut off between the question about the day and the download => the guard starts the old engine again, extracts/.new goes, the kept downloads stay
  - I2.empty => no note at all in the changes folder => nothing kept, the download figure counts every region
  - I2.unknown => a note naming a region the map does not hold => that key is simply not among the chosen regions
  - I2.malformed => a note whose day is not a day (kept_day=270199) => nothing kept, every region counted
  - I2.dependency-gone => the changes folder cannot be read => nothing kept and no speed, the figures still answer
  - I2.repeated => Review asked twice for the same change => the same figures, nothing written
  - I2.concurrent => the refresh writes the note while Review reads it => the note is renamed into place, so a read sees the whole old or the whole new note
  - I2.crash => n/a: Review writes nothing, so there is nothing half done to recover
  - I3.empty => a failure with no code at all => the generic sentence, no code name shown
  - I3.unknown => a code the table does not know => the generic sentence, the code itself never shown
  - I3.malformed => n/a: the code is read against a fixed pattern before it reaches the sentence table
  - I3.dependency-gone => no map date to show => the sentence says the previous map is back without a date
  - I3.repeated => the same code asked twice => the same sentence, the page holds no state
  - I3.concurrent => n/a: the sentence is a pure function of the code and its numbers
  - I3.crash => n/a: nothing is written while the sentence is built
  - I4.empty => an empty note file => nothing kept, no speed
  - I4.unknown => a line the planner does not know => nothing kept, no speed (the note is read strictly)
  - I4.malformed => a day of 5 or 7 digits, or a key with .. in it => nothing kept
  - I4.dependency-gone => the note is a symbolic link or over 4 KB => not read at all, nothing kept
  - I4.repeated => the refresh notes its kept regions twice => each call replaces its own part and carries the other
  - I4.concurrent => the planner reads while the refresh writes => the note is moved into place, never written in halves
  - I4.crash => the refresh stops after the switch, before the note => the kept downloads are there with their day, the note is the older one: nothing is kept until the next rebuild
- **laws**:
  - LAW1 | The planner counts a kept download only while the day of the kept map data is at most 6 days before today, for every day of a wide range | generator=test_a_change_that_adds_a_region_counts_the_kept_downloads_while_the_service_still_has_their_day | observation=the download figure of Review is the added region alone up to 6 days and the whole list from 7 days on | mutant=counting the kept downloads whatever the age of their day
    - LAW1: could-not-verify: no tool can check, in any language, that the generator 'test_a_change_that_adds_a_region_counts_the_kept_downloads_while_the_service_still_has_their_day' generates inputs; the law is recorded as stated, and the review judges it
  - LAW2 | A note the refresh writes is read back as the same kept regions, the same day and the same speed, for every day and every set of keys the refresh can write | generator=test_the_downloads_note_as_the_refresh_writes_it_gives_the_kept_regions_their_day_and_the_last_speed | observation=the note read back holds the keys, the day and the speed that were written | mutant=reading the day as the day the note was read instead of the day in it
    - LAW2: could-not-verify: no tool can check, in any language, that the generator 'test_the_downloads_note_as_the_refresh_writes_it_gives_the_kept_regions_their_day_and_the_last_speed' generates inputs; the law is recorded as stated, and the review judges it
- **messages**:
  - MSG1 | a rebuild that ended with the code mixed_days | the regions of the map could not all be had of the same day | the service had already published a new day for one of them while the update ran | the current map keeps working with its date, the change is kept, press "Try again" in a while | test=test_an_update_whose_regions_were_not_all_of_one_day_says_so_and_keeps_the_current_map
  - MSG2 | an update whose regions cannot all be had of one day, on the Pi's own output | the regions cannot all be had of one day | one region has no file of that day, or the service leads it to a name with no day | the current map keeps serving; start the update again later, when the service has every region of one day | test=test_an_update_that_cannot_have_one_day_for_every_region_stops_and_keeps_the_current_map
- **tests**:
  - tests/deploy/test_tiles_refresh_same_day.py
  - tests/deploy/test_tiles_refresh_regions.py
  - tests/deploy/test_tiles_refresh_script.py
  - tests/deploy/conftest.py
  - tests/deploy/shims/_shim.py
  - tests/unit/application/roadmap/test_messages.py
  - tests/unit/application/roadmap/test_road_map_service.py
  - tests/unit/adapters/roadmap/test_change_queue.py
- **red**: `nwave-ai tests run -- uv run --project ~/Developer/TravellingOffroaderProblem pytest tests/deploy/test_tiles_refresh_same_day.py tests/unit/application/roadmap/test_messages.py tests/unit/application/roadmap/test_road_map_service.py tests/unit/adapters/roadmap/test_change_queue.py -q -p no:randomly -k 'test_every_region_of_an_update_is_downloaded_from_the_address_of_one_and_the_same_day or test_the_eight_regions_of_a_map_refresh_are_downloaded_from_the_addresses_of_one_day or test_a_region_the_service_has_already_published_again_is_taken_of_the_day_the_others_have or test_an_update_that_cannot_have_one_day_for_every_region_stops_and_keeps_the_current_map or test_a_service_that_does_not_answer_at_all_stops_the_update_as_a_download_that_failed or test_a_change_downloads_only_the_region_it_adds_of_the_day_the_kept_downloads_hold or test_a_change_whose_kept_downloads_do_not_hold_one_day_downloads_every_region_of_one_fresh_day or test_each_kept_download_holds_the_day_of_its_map_data_and_the_note_tells_it_to_the_planner or test_the_disk_a_change_needs_counts_every_region_it_will_really_download or test_the_day_is_asked_for_with_head_requests_through_the_one_service_that_may_reach_the_internet or test_a_change_that_adds_a_region_counts_the_kept_downloads_while_the_service_still_has_their_day or test_a_change_that_only_removes_a_region_downloads_nothing_whatever_the_age_of_the_kept_day or test_a_running_change_whose_kept_downloads_are_too_old_counts_every_region_it_downloads or test_every_failure_code_is_told_in_plain_words_with_the_previous_map_and_the_kept_change or test_an_update_whose_regions_were_not_all_of_one_day_says_so_and_keeps_the_current_map or test_the_downloads_note_as_the_refresh_writes_it_gives_the_kept_regions_their_day_and_the_last_speed or test_a_note_of_an_older_pi_names_no_day_and_still_gives_the_speed_it_measured or test_a_note_whose_day_is_not_a_day_keeps_nothing or test_every_region_is_asked_for_its_file_of_the_day_before_the_download_begins or test_an_address_the_service_sends_to_another_host_is_no_day_and_stops_the_update' --junitxml=.scratch/red.xml` exited 1 in 65.974s
  - failing on the pre-feature tree (17): test_every_region_of_an_update_is_downloaded_from_the_address_of_one_and_the_same_day[three regions], test_a_region_the_service_has_already_published_again_is_taken_of_the_day_the_others_have[in the middle], test_an_update_that_cannot_have_one_day_for_every_region_stops_and_keeps_the_current_map[no file of the day], test_a_service_that_does_not_answer_at_all_stops_the_update_as_a_download_that_failed, test_a_change_downloads_only_the_region_it_adds_of_the_day_the_kept_downloads_hold, test_a_change_whose_kept_downloads_do_not_hold_one_day_downloads_every_region_of_one_fresh_day[days differ], test_each_kept_download_holds_the_day_of_its_map_data_and_the_note_tells_it_to_the_planner, test_a_change_that_adds_a_region_counts_the_kept_downloads_while_the_service_still_has_their_day[seven days old], test_an_update_whose_regions_were_not_all_of_one_day_says_so_and_keeps_the_current_map[with a kept change-with a map date], test_every_failure_code_is_told_in_plain_words_with_the_previous_map_and_the_kept_change, test_the_eight_regions_of_a_map_refresh_are_downloaded_from_the_addresses_of_one_day, test_the_day_is_asked_for_with_head_requests_through_the_one_service_that_may_reach_the_internet, test_an_update_that_cannot_have_one_day_for_every_region_stops_and_keeps_the_current_map[a name without a day], test_an_update_that_cannot_have_one_day_for_every_region_stops_and_keeps_the_current_map[the file goes while downloading], test_a_change_that_only_removes_a_region_downloads_nothing_whatever_the_age_of_the_kept_day[sixty days old], test_the_disk_a_change_needs_counts_every_region_it_will_really_download, test_a_change_that_adds_a_region_counts_the_kept_downloads_while_the_service_still_has_their_day[six days old]
  - tests (read from the run): 0 errors, 39 failures, 0 passed, 0 skipped, 39 tests in 64.12s
  - slowest: 5.81s call test_a_change_downloads_only_the_region_it_adds_of_the_day_the_kept_downloads_hold
  - slowest: 5.80s call test_a_change_whose_kept_downloads_do_not_hold_one_day_downloads_every_region_of_one_fresh_day[days differ]
  - slowest: 5.80s call test_a_change_whose_kept_downloads_do_not_hold_one_day_downloads_every_region_of_one_fresh_day[a record without a day]
  - slowest: 5.79s call test_a_change_whose_kept_downloads_do_not_hold_one_day_downloads_every_region_of_one_fresh_day[the kept day has no file]
  - slowest: 5.03s call test_an_update_that_cannot_have_one_day_for_every_region_stops_and_keeps_the_current_map[no file of the day]
  - slowest: 4.66s call test_a_service_that_does_not_answer_at_all_stops_the_update_as_a_download_that_failed
  - slowest: 4.66s call test_each_kept_download_holds_the_day_of_its_map_data_and_the_note_tells_it_to_the_planner
  - slowest: 4.65s call test_an_update_that_cannot_have_one_day_for_every_region_stops_and_keeps_the_current_map[a name without a day]
  - slowest: 4.58s call test_an_address_the_service_sends_to_another_host_is_no_day_and_stops_the_update
  - slowest: 4.03s call test_every_region_of_an_update_is_downloaded_from_the_address_of_one_and_the_same_day[two regions]
  ```text
  FAILED tests/deploy/test_tiles_refresh_same_day.py::test_every_region_of_an_update_is_downloaded_from_the_address_of_one_and_the_same_day[three regions]
  FAILED tests/deploy/test_tiles_refresh_same_day.py::test_the_eight_regions_of_a_map_refresh_are_downloaded_from_the_addresses_of_one_day
  FAILED tests/deploy/test_tiles_refresh_same_day.py::test_a_region_the_service_has_already_published_again_is_taken_of_the_day_the_others_have[first]
  FAILED tests/deploy/test_tiles_refresh_same_day.py::test_a_region_the_service_has_already_published_again_is_taken_of_the_day_the_others_have[in the middle]
  FAILED tests/deploy/test_tiles_refresh_same_day.py::test_a_region_the_service_has_already_published_again_is_taken_of_the_day_the_others_have[last]
  FAILED tests/deploy/test_tiles_refresh_same_day.py::test_an_update_that_cannot_have_one_day_for_every_region_stops_and_keeps_the_current_map[no file of the day]
  FAILED tests/deploy/test_tiles_refresh_same_day.py::test_an_update_that_cannot_have_one_day_for_every_region_stops_and_keeps_the_current_map[a name without a day]
  FAILED tests/deploy/test_tiles_refresh_same_day.py::test_an_update_that_cannot_have_one_day_for_every_region_stops_and_keeps_the_current_map[the file goes while downloading]
  FAILED tests/deploy/test_tiles_refresh_same_day.py::test_a_service_that_does_not_answer_at_all_stops_the_update_as_a_download_that_failed
  FAILED tests/deploy/test_tiles_refresh_same_day.py::test_an_address_the_service_sends_to_another_host_is_no_day_and_stops_the_update
  FAILED tests/deploy/test_tiles_refresh_same_day.py::test_a_change_downloads_only_the_region_it_adds_of_the_day_the_kept_downloads_hold
  FAILED tests/deploy/test_tiles_refresh_same_day.py::test_a_change_whose_kept_downloads_do_not_hold_one_day_downloads_every_region_of_one_fresh_day[days differ]
  FAILED tests/deploy/test_tiles_refresh_same_day.py::test_a_change_whose_kept_downloads_do_not_hold_one_day_downloads_every_region_of_one_fresh_day[a record without a day]
  FAILED tests/deploy/test_tiles_refresh_same_day.py::test_a_change_whose_kept_downloads_do_not_hold_one_day_downloads_every_region_of_one_fresh_day[the kept day has no file]
  FAILED tests/deploy/test_tiles_refresh_same_day.py::test_the_disk_a_change_needs_counts_every_region_it_will_really_download
  FAILED tests/deploy/test_tiles_refresh_same_day.py::test_each_kept_download_holds_the_day_of_its_map_data_and_the_note_tells_it_to_the_planner
  FAILED tests/deploy/test_tiles_refresh_same_day.py::test_the_day_is_asked_for_with_head_requests_through_the_one_service_that_may_reach_the_internet
  FAILED tests/deploy/test_tiles_refresh_same_day.py::test_every_region_is_asked_for_its_file_of_the_day_before_the_download_begins
  FAILED tests/unit/application/roadmap/test_messages.py::test_every_failure_code_is_told_in_plain_words_with_the_previous_map_and_the_kept_change
  FAILED tests/unit/application/roadmap/test_messages.py::test_an_update_whose_regions_were_not_all_of_one_day_says_so_and_keeps_the_current_map[with a kept change-with a map date]
  FAILED tests/unit/application/roadmap/test_messages.py::test_an_update_whose_regions_were_not_all_of_one_day_says_so_and_keeps_the_current_map[with a kept change-without one]
  FAILED tests/unit/application/roadmap/test_messages.py::test_an_update_whose_regions_were_not_all_of_one_day_says_so_and_keeps_the_current_map[without one-with a map date]
  FAILED tests/unit/application/roadmap/test_messages.py::test_an_update_whose_regions_were_not_all_of_one_day_says_so_and_keeps_the_current_map[without one-without one]
  FAILED tests/unit/application/roadmap/test_road_map_service.py::test_a_change_that_adds_a_region_counts_the_kept_downloads_while_the_service_still_has_their_day[of today]
  FAILED tests/unit/application/roadmap/test_road_map_service.py::test_a_change_that_adds_a_region_counts_the_kept_downloads_while_the_service_still_has_their_day[six days old]
  FAILED tests/unit/application/roadmap/test_road_map_service.py::test_a_change_that_adds_a_region_counts_the_kept_downloads_while_the_service_still_has_their_day[seven days old]
  FAILED tests/unit/application/roadmap/test_road_map_service.py::test_a_change_that_adds_a_region_counts_the_kept_downloads_while_the_service_still_has_their_day[sixty days old]
  FAILED tests/unit/application/roadmap/test_road_map_service.py::test_a_change_that_adds_a_region_counts_the_kept_downloads_while_the_service_still_has_their_day[of no day at all]
  FAILED tests/unit/application/roadmap/test_road_map_service.py::test_a_change_that_only_removes_a_region_downloads_nothing_whatever_the_age_of_the_kept_day[of today]
  FAILED tests/unit/application/roadmap/test_road_map_service.py::test_a_change_that_only_removes_a_region_downloads_nothing_whatever_the_age_of_the_kept_day[sixty days old]
  FAILED tests/unit/application/roadmap/test_road_map_service.py::test_a_running_change_whose_kept_downloads_are_too_old_counts_every_region_it_downloads
  FAILED tests/unit/adapters/roadmap/test_change_queue.py::test_the_downloads_note_as_the_refresh_writes_it_gives_the_kept_regions_their_day_and_the_last_speed
  FAILED tests/unit/adapters/roadmap/test_change_queue.py::test_a_note_of_an_older_pi_names_no_day_and_still_gives_the_speed_it_measured
  FAILED tests/unit/adapters/roadmap/test_change_queue.py::test_a_note_whose_day_is_not_a_day_keeps_nothing[too short]
  FAILED tests/unit/adapters/roadmap/test_change_queue.py::test_a_note_whose_day_is_not_a_day_keeps_nothing[too long]
  FAILED tests/unit/adapters/roadmap/test_change_queue.py::test_a_note_whose_day_is_not_a_day_keeps_nothing[no such day]
  FAILED tests/unit/adapters/roadmap/test_change_queue.py::test_a_note_whose_day_is_not_a_day_keeps_nothing[a word]
  FAILED tests/unit/adapters/roadmap/test_change_queue.py::test_a_note_whose_day_is_not_a_day_keeps_nothing[nothing]
  39 failed, 186 deselected in 64.98s (0:01:04)
  [nwave tests] receipt: {"candidate": {}, "class": "long", "command": ["uv", "run", "--project", "~/Developer/TravellingOffroaderProblem", "pytest", "tests/deploy/test_tiles_refresh_same_day.py", "tests/unit/application/roadmap/test_messages.py", "tests/unit/application/roadmap/test_road_map_service.py", "tests/unit/adapters/roadmap/test_change_queue.py", "-q", "-p", "no:randomly", "-k", "test_every_region_of_an_update_is_downloaded_from_the_address_of_one_and_the_same_day or test_the_eight_regions_of_a_map_refresh_are_downloaded_from_the_addresses_of_one_day or test_a_region_the_service_has_already_published_again_is_taken_of_the_day_the_others_have or test_an_update_that_cannot_have_one_day_for_every_region_stops_and_keeps_the_current_map or test_a_service_that_does_not_answer_at_all_stops_the_update_as_a_download_that_failed or test_a_change_downloads_only_the_region_it_adds_of_the_day_the_kept_downloads_hold or test_a_change_whose_kept_downloads_do_not_hold_one_day_downloads_every_region_of_one_fresh_day or test_each_kept_download_holds_the_day_of_its_map_data_and_the_note_tells_it_to_the_planner or test_the_disk_a_change_needs_counts_every_region_it_will_really_download or test_the_day_is_asked_for_with_head_requests_through_the_one_service_that_may_reach_the_internet or test_a_change_that_adds_a_region_counts_the_kept_downloads_while_the_service_still_has_their_day or test_a_change_that_only_removes_a_region_downloads_nothing_whatever_the_age_of_the_kept_day or test_a_running_change_whose_kept_downloads_are_too_old_counts_every_region_it_downloads or test_every_failure_code_is_told_in_plain_words_with_the_previous_map_and_the_kept_change or test_an_update_whose_regions_were_not_all_of_one_day_says_so_and_keeps_the_current_map or test_the_downloads_note_as_the_refresh_writes_it_gives_the_kept_regions_their_day_and_the_last_speed or test_a_note_of_an_older_pi_names_no_day_and_still_gives_the_speed_it_measured or test_a_note_whose_day_is_not_a_day_keeps_nothing or test_every_region_is_asked_for_its_file_of_the_day_before_the_download_begins or test_an_address_the_service_sends_to_another_host_is_no_day_and_stops_the_update", "--junitxml=.scratch/red.xml"], "concurrency": null, "duration_seconds": 65.758, "events": null, "exit": 1, "nested": true, "outcome": "completed", "peak_memory_kb": 287904, "peak_memory_note": null, "refusal": null, "root": "~/Developer/TravellingOffroaderProblem/.git/worktrees/same-day-map-update/nwdes/nwexpress/same-day-map-update/red-tree", "schema": 1, "ticket": 724, "time_limit_seconds": null, "wait_seconds": 0.0}
  ```
- **results**:
  - .scratch/red.xml

## 9. craft: Craft the change (revision 3)

- **green**: `nwave-ai tests run -- uv run --project ~/Developer/TravellingOffroaderProblem pytest tests/deploy/test_tiles_refresh_same_day.py tests/unit/application/roadmap tests/unit/adapters/roadmap tests/unit/domain/roadmap tests/unit/application/catalog/test_project_service.py -q -p no:randomly --junitxml=.scratch/green.xml` exited 0 in 78.369s
  - tests (read from the run): 0 errors, 0 failures, 395 passed, 0 skipped, 395 tests in 76.89s
  - slowest: 5.95s call test_a_change_whose_kept_downloads_do_not_hold_one_day_downloads_every_region_of_one_fresh_day[the kept day has no file]
  - slowest: 5.91s call test_a_change_whose_kept_downloads_do_not_hold_one_day_downloads_every_region_of_one_fresh_day[days differ]
  - slowest: 5.89s call test_a_change_whose_kept_downloads_do_not_hold_one_day_downloads_every_region_of_one_fresh_day[a record without a day]
  - slowest: 5.83s call test_a_change_downloads_only_the_region_it_adds_of_the_day_the_kept_downloads_hold
  - slowest: 5.81s call test_the_day_of_the_kept_downloads_stays_in_the_note_beside_a_measured_speed
  - slowest: 5.50s call test_a_change_that_only_removes_regions_downloads_nothing_whatever_the_age_of_the_kept_day[sixty days old]
  - slowest: 5.43s call test_a_change_that_only_removes_regions_downloads_nothing_whatever_the_age_of_the_kept_day[one day old]
  - slowest: 4.66s call test_each_kept_download_holds_the_day_of_its_map_data_and_the_note_tells_it_to_the_planner
  - slowest: 1.78s call test_a_download_that_broke_with_404_inside_a_number_is_a_download_that_failed
  - slowest: 1.78s call test_an_update_that_cannot_have_one_day_for_every_region_stops_and_keeps_the_current_map[the file goes while downloading]
  ```text
  [nwave tests] WARNING: the RAM temporary folder cannot be used: the folder /dev/shm does not exist; the run falls back to disk, folder ~/.cache/nwave/test-run-disk/nwave-tests-disk-d0hm0jgm
  ........................................................................ [ 18%]
  ........................................................................ [ 36%]
  ........................................................................ [ 54%]
  ........................................................................ [ 72%]
  ........................................................................ [ 91%]
  ...................................                                      [100%]
  395 passed in 77.36s (0:01:17)
  [nwave tests] receipt: {"candidate": {}, "class": "long", "command": ["uv", "run", "--project", "~/Developer/TravellingOffroaderProblem", "pytest", "tests/deploy/test_tiles_refresh_same_day.py", "tests/unit/application/roadmap", "tests/unit/adapters/roadmap", "tests/unit/domain/roadmap", "tests/unit/application/catalog/test_project_service.py", "-q", "-p", "no:randomly", "--junitxml=.scratch/green.xml"], "concurrency": null, "duration_seconds": 78.079, "events": null, "exit": 0, "nested": true, "outcome": "completed", "peak_memory_kb": 109760, "peak_memory_note": null, "refusal": null, "root": "~/Developer/TravellingOffroaderProblem/lanes/same-day-map-update", "schema": 1, "ticket": 736, "time_limit_seconds": null, "wait_seconds": 0.0}
  ```
- **results**:
  - .scratch/green.xml
- **scorecard**: `sh -c 'uv run --project ~/Developer/TravellingOffroaderProblem ruff format --check . && uv run --project ~/Developer/TravellingOffroaderProblem ruff check . && uv run --project ~/Developer/TravellingOffroaderProblem mypy && uv run --project ~/Developer/TravellingOffroaderProblem lint-imports'` exited 0 in 0.387s
  ```text
  682 files already formatted
  All checks passed!
  Success: no issues found in 207 source files

  ╔══╗─────────▶╔╗ ╔╗      ╔╗◀───┐
  ╚╣╠╝◀─────┐  ╔╝╚╗║║────▶╔╝╚╗   │
   ║║   ╔══╦══╦╩╗╔╝║║  ╔╦═╩╗╔╝╔═╦══╗
   ║║╔══╣╔╗║╔╗║╔╣║ ║║ ╔╬╣╔╗║║ ║│║╔═╝
  ╔╣╠╣║║║╚╝║╚╝║║║╚╗║╚═╝║║║║║╚╗║═╣║
  ╚══╩╩╩╣╔═╩══╩╝╚═╝╚═══╩╩╝╚╩═╩╩═╩╝
    └──▶║║                    ▲
        ╚╝────────────────────┘


  ---------
  Contracts
  ---------

  Analyzed 262 files, 1405 dependencies.
  --------------------------------------

  Layers: bootstrap > adapters > application > domain KEPT
  Domain forbidden: frameworks, I/O and logging KEPT
  Application forbidden: infrastructure frameworks (logging via EventLog port) KEPT
  Adapter independence KEPT
  Domain catalog does not import planning, export or routing KEPT
  Domain routing does not import planning or export KEPT
  Domain planning does not import export KEPT
  Application facades: other modules reach platform only through its facade KEPT (7 ignored imports)
  Application facades: other modules reach catalog only through its facade KEPT (9 ignored imports)
  Application facades: other modules reach planning only through its facade KEPT (5 ignored imports)
  Application facades: other modules reach routing only through its facade KEPT (9 ignored imports)
  Application facades: other modules reach export only through its facade KEPT (3 ignored imports)
  Domain roadmap imports nothing from application or other domain modules except
  catalog.coordinate KEPT
  Application facades: other modules reach roadmap only through its facade KEPT (4 ignored imports)
  ortools only in adapters.solver KEPT

  Contracts: 15 kept, 0 broken.
  ```
- **typesafe**: refused: the repository configuration .nwave/config.json declares "jev": "unauthorized", so no question and no state were sent to the service

## 11. selfreview: Self-review (revision 4)


## 12. handoff: Hand off (revision 1)

- **summary** (sentences the diff backs):
  - A download that crosses midnight or lasts days therefore carries one day.
  - Candidate commit:5ae1c9fc624459d69c21784cae68e1206f8d2383 over the pre-feature base 5769930ffa7b40759cc27f287ab279d048a41d7f, which is the tree the recorded RED ran on with the declared test files copied over it.
  - The corrected weekly test ran 10000 examples with the deep profile, 0 failing and 0 invalid.
- **not_verified**:
  - The Pi itself: nothing was deployed and no update was run on it; the whole refresh is observed through the offline shims for docker, compose, curl, df and flock.
  - Real docker, compose and osmium: the merge, the tile build and the switch are the shims' stand-ins, as in every offline case of this script.
  - A download that really crosses midnight at the service: it is observed with a fake service that publishes a newer day, and with the read-only HEAD run against the real service, not with a download of hours.
  - Mutation testing: not run.
  - A 404 of default_speeds.json during the download is reported as region_missing, because a 404 that names no file is read as a missing border. Known before this delivery and out of its scope.
  - The other codes that also end before any switch (disk, memory, routing_status, locked, bad_request and a download that failed early) still say 'The previous road map is back'. They are left unchanged on purpose: acceptance 10 asks that every other sentence stays exactly as it is.
  - The browser cases, the screenshots and the shellcheck and actionlint job: left to the CI run the host starts on this commit; the pre-commit shellcheck hook ran and passed on both changed scripts.
  - The acceptance case test_the_rebuild_stops_during_the_build_when_the_owner_asks_and_the_served_map_is_unchanged fails under nwave-ai tests run on this Mac and passes with plain pytest; it also fails under the runner on the pre-feature commit 5769930f, so it is the runner's slowness against its 30 s budget and not this change.
- **pre-review receipt** (run by the tool when this record was written):
  - candidate: commit 5ae1c9fc624459d69c21784cae68e1206f8d2383
  - no checks declared
