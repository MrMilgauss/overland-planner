// The shell every dialog of the app uses (D399): the Escape key is read on the dialog itself, so with one dialog open
// over another only the one holding the focus closes, and a press beside a dialog keeps the focus inside it instead of
// letting the browser take it to the page behind.
//
// jsdom moves no focus on a press, so what a unit test can see of that press is that the shell refuses the browser's
// default for a press on the backdrop itself and allows it inside the dialog. That the focus then really stays inside,
// and that Escape still closes the dialog afterwards, is what the browser test tests/e2e/plan-dialog.spec.ts reads.
// bypass: no Hypothesis in the web stack (EXEMPT FROM PARADIGM); two fixed shells.
import '@testing-library/jest-dom/vitest';
import { cleanup, fireEvent, render, screen } from '@testing-library/svelte';
import { createRawSnippet } from 'svelte';
import { afterEach, describe, expect, it, vi } from 'vitest';
import Modal from './Modal.svelte';

afterEach(cleanup);

const body = () => createRawSnippet(() => ({ render: () => '<p>what it says</p>' }));

function open(title: string) {
  const onclose = vi.fn();
  render(Modal, { props: { title, onclose, children: body() } });
  return { dialog: screen.getByRole('dialog', { name: title }), onclose };
}

const backdropOf = (dialog: HTMLElement): HTMLElement => dialog.parentElement as HTMLElement;

describe('the modal shell', () => {
  it('refuses the browser its press beside the dialog, so the focus stays inside', async () => {
    const { dialog, onclose } = open('Plan the route');
    expect(dialog.contains(document.activeElement), 'it opens with the focus inside').toBe(true);

    const beside = await fireEvent.mouseDown(backdropOf(dialog));
    const inside = await fireEvent.mouseDown(dialog);

    expect(beside, 'the press beside the dialog is the shell’s to refuse').toBe(false);
    expect(inside, 'a press inside the dialog is left alone').toBe(true);
    expect(dialog, 'a press beside the dialog leaves it open').toBeVisible();
    expect(onclose).not.toHaveBeenCalled();
  });

  it('closes on Escape only the dialog on top, never the one under it', async () => {
    const under = open('Trail details');
    const over = open('Drive it the other way');
    expect(over.dialog.contains(document.activeElement), 'the top dialog holds the focus').toBe(
      true,
    );

    fireEvent.mouseDown(backdropOf(over.dialog));
    await fireEvent.keyDown(document.activeElement as HTMLElement, { key: 'Escape' });

    expect(over.onclose).toHaveBeenCalledTimes(1);
    expect(under.onclose, 'the dialog under it keeps its own key').not.toHaveBeenCalled();
  });
});
