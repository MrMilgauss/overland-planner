// The grid's name (D357): cut to its width with an ellipsis; only when it is cut (scrollWidth > clientWidth, measured
// again through a ResizeObserver) it is focusable and shows the full name as a tooltip on hover, focus and tap (a tap
// toggles, a tap elsewhere or Escape closes). Never the native title; the full text stays in the DOM.
// bypass: no Hypothesis in the web stack (EXEMPT FROM PARADIGM, step 03-10); the opening and closing gestures are a
// closed table.
import '@testing-library/jest-dom/vitest';
import { fireEvent, render, screen } from '@testing-library/svelte';
import { afterEach, describe, expect, it, vi } from 'vitest';
import CutName from './CutName.svelte';

const LONG = "Strada dell'Assietta, Colle delle Finestre and the Sestriere ridge";

/** jsdom has no layout: the element's widths are what the test says, and the observer is the test's. */
function layout(scroll: number, client: number): { resize: () => void } {
  const callbacks: (() => void)[] = [];
  const widths = { scroll, client };
  vi.spyOn(HTMLElement.prototype, 'scrollWidth', 'get').mockImplementation(() => widths.scroll);
  vi.spyOn(HTMLElement.prototype, 'clientWidth', 'get').mockImplementation(() => widths.client);
  vi.stubGlobal(
    'ResizeObserver',
    class {
      constructor(callback: () => void) {
        callbacks.push(callback);
      }
      observe(): void {}
      disconnect(): void {}
    },
  );
  return {
    resize: () => {
      [widths.scroll, widths.client] = [widths.client, widths.scroll];
      callbacks.forEach((callback) => callback());
    },
  };
}

const nameEl = (): HTMLElement => screen.getByText(LONG, { selector: '.cut-name' });
const tooltip = (): HTMLElement | null => document.querySelector('[role="tooltip"]');

afterEach(() => {
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

describe('A cut name', () => {
  it.each([
    [
      'hover',
      (el: HTMLElement) => fireEvent.pointerEnter(el, { pointerType: 'mouse' }),
      (el: HTMLElement) => fireEvent.pointerLeave(el, { pointerType: 'mouse' }),
    ],
    ['focus', (el: HTMLElement) => fireEvent.focus(el), (el: HTMLElement) => fireEvent.blur(el)],
    ['tap', (el: HTMLElement) => fireEvent.click(el), (el: HTMLElement) => fireEvent.click(el)],
    [
      'tap, then a tap elsewhere',
      (el: HTMLElement) => fireEvent.click(el),
      () => fireEvent.pointerDown(document.body),
    ],
    [
      'focus, then Escape',
      (el: HTMLElement) => fireEvent.focus(el),
      () => fireEvent.keyDown(window, { key: 'Escape' }),
    ],
  ])('shows the full name on %s and hides it again', async (_, open, close) => {
    layout(400, 120);
    render(CutName, { props: { name: LONG } });
    expect(nameEl()).toHaveAttribute('tabindex', '0');
    expect(tooltip()).toBeNull();

    await open(nameEl());

    expect(tooltip()).toHaveTextContent(LONG);
    expect(tooltip()).toHaveAttribute('aria-hidden', 'true');
    await close(nameEl());
    expect(tooltip()).toBeNull();
  });

  it('keeps the full name as its accessible text and never uses the native title', () => {
    layout(400, 120);
    const { container } = render(CutName, { props: { name: LONG } });

    expect(nameEl()).toHaveTextContent(LONG);
    expect(container.querySelector('[title]')).toBeNull();
  });
});

describe('A name that fits', () => {
  it('is not focusable and shows no tooltip on hover, focus or tap', async () => {
    layout(80, 120);
    render(CutName, { props: { name: LONG } });

    await fireEvent.pointerEnter(nameEl(), { pointerType: 'mouse' });
    await fireEvent.focus(nameEl());
    await fireEvent.click(nameEl());

    expect(nameEl()).not.toHaveAttribute('tabindex');
    expect(tooltip()).toBeNull();
  });

  it('is measured again on a resize: cut once narrower, and back', async () => {
    const { resize } = layout(80, 120);
    render(CutName, { props: { name: LONG } });
    expect(nameEl()).not.toHaveAttribute('tabindex');

    resize();
    await Promise.resolve();
    await vi.waitFor(() => expect(nameEl()).toHaveAttribute('tabindex', '0'));
    resize();
    await vi.waitFor(() => expect(nameEl()).not.toHaveAttribute('tabindex'));
  });
});
