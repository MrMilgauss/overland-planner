// The places of the trip that are towns the planner added (D40, D41). The planner takes a town out of a run by the
// place it became, and only the trip's own list names that place: the itinerary names the row, not the place. So the
// stints dialog reads the places of the trip and asks here which one this row is: the place the planner added that
// carries the town's name. Two places of one name are no answer, and the dialog says so in plain words instead of
// taking the wrong night out of the trip.
import { PlannerError, type Item } from './api';

export class TownPlaces {
  readonly #places: Item[];

  constructor(items: readonly Item[]) {
    this.#places = items.filter((item) => item.added_by_planner === true);
  }

  /** The place the town `name` became; raises a `PlannerError` carrying its own sentence when the trip holds no such
   * place, or more than one. */
  idOf(name: string): string {
    const found = this.#places.filter((place) => place.name === name);
    if (found.length === 1) return found[0].id;
    if (found.length === 0) {
      throw new PlannerError(
        `${name} is no longer a place of your trip, so the planner cannot take it out. Close this box and open it again.`,
      );
    }
    throw new PlannerError(
      `Your trip holds ${found.length} places named ${name}, so the planner cannot tell which night to take out. Remove the one you mean in the list of your trip.`,
    );
  }
}
