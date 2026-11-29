// The tooltip of a non-control (a cut name, a status icon): open on hover (a mouse), on focus and on tap (a tap
// toggles it); a tap elsewhere or Escape closes it. The element wires the handlers; the window wires `key` and
// `elsewhere`. Never the native title (no tap on the iPhone, no keyboard).
export class TapTip {
  open = $state(false);
  #focused = false;
  #pointer = ''; // the kind of the last pointer press, until its click
  #openAtPress: boolean | undefined;

  enter = (event: PointerEvent): void => {
    if (event.pointerType === 'mouse') this.open = true;
  };

  leave = (event: PointerEvent): void => {
    if (event.pointerType === 'mouse') this.open = this.#focused;
  };

  press = (event: PointerEvent): void => {
    this.#pointer = event.pointerType ?? '';
    this.#openAtPress = this.open;
  };

  tap = (): void => {
    const before = this.#openAtPress ?? this.open;
    this.#openAtPress = undefined;
    if (this.#pointer !== 'mouse') this.open = !before;
    this.#pointer = '';
  };

  focus = (): void => {
    this.#focused = true;
    this.open = true;
  };

  blur = (): void => {
    this.#focused = false;
    this.open = false;
  };

  key = (event: KeyboardEvent): void => {
    if (event.key === 'Escape') this.open = false;
  };

  /** A press outside `box` closes the tooltip. */
  elsewhere = (event: PointerEvent, box: HTMLElement | undefined): void => {
    if (this.open && box && !box.contains(event.target as Node)) this.open = false;
  };
}
