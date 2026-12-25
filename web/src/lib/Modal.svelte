<script lang="ts">
  // The shell of the details and reverse dialogs (D399): a modal dialog over the page named by its title, a Close (×)
  // button, Escape to leave, the Tab key kept inside. One may open over another (the reverse dialog over the details):
  // the keys are read on the dialog itself, so only the one holding the focus answers. The focus goes to the first
  // control when it opens and back to where it was when it goes, and a press beside the dialog keeps it there, so
  // Escape still closes the dialog after a stray tap and still closes only the one on top.
  import { onMount, type Snippet } from 'svelte';

  let {
    title,
    onclose,
    wide = false,
    children,
  }: {
    title: string;
    onclose: () => void;
    wide?: boolean;
    children: Snippet;
  } = $props();

  const uid = $props.id();
  let box = $state<HTMLDivElement | undefined>();

  const stops = (): HTMLElement[] =>
    box
      ? [
          ...box.querySelectorAll<HTMLElement>(
            'button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled])',
          ),
        ]
      : [];

  onMount(() => {
    const before = document.activeElement as HTMLElement | null;
    (box?.querySelector<HTMLElement>('[data-autofocus]') ?? stops()[0])?.focus();
    return () => before?.focus?.();
  });

  /** A press beside the dialog, on the backdrop itself, keeps the focus where it is: the browser would otherwise
   * take it out of the dialog, and the Escape key, read on the dialog, would reach nothing. The press does nothing
   * else, so a tap beside a dialog still leaves it open. */
  function pressedBeside(event: MouseEvent): void {
    if (event.target === event.currentTarget) event.preventDefault();
  }

  function keydown(event: KeyboardEvent): void {
    if (event.key === 'Escape') {
      event.preventDefault();
      event.stopPropagation();
      onclose();
      return;
    }
    if (event.key !== 'Tab') return;
    const all = stops();
    if (all.length === 0) return;
    const [first, last] = [all[0], all[all.length - 1]];
    if (event.shiftKey && document.activeElement === first) {
      event.preventDefault();
      last.focus();
    } else if (!event.shiftKey && document.activeElement === last) {
      event.preventDefault();
      first.focus();
    }
  }
</script>

<div class="backdrop" role="presentation" onmousedown={pressedBeside}>
  <div
    class="dialog"
    class:wide
    role="dialog"
    aria-modal="true"
    aria-labelledby={`${uid}-title`}
    tabindex="-1"
    bind:this={box}
    onkeydown={keydown}
  >
    <header>
      <h2 id={`${uid}-title`}>{title}</h2>
      <button type="button" class="x" aria-label="Close" onclick={onclose}>×</button>
    </header>
    {@render children()}
  </div>
</div>

<style>
  .backdrop {
    position: fixed;
    inset: 0;
    z-index: 30;
    display: grid;
    place-items: center;
    padding: var(--space-4);
    background: rgb(0 0 0 / 0.45);
  }
  .dialog {
    box-sizing: border-box;
    width: min(30rem, 100%);
    max-height: calc(100dvh - 2 * var(--space-4));
    overflow-x: hidden;
    overflow-y: auto;
    display: grid;
    gap: var(--space-3);
    padding: var(--space-4);
    border: 1px solid var(--color-border);
    border-radius: var(--radius-md);
    background: var(--color-bg);
    color: var(--color-text);
    box-shadow: 0 8px 24px rgb(0 0 0 / 0.35);
  }
  .dialog.wide {
    width: min(36rem, 100%);
  }
  header {
    display: flex;
    align-items: center;
    gap: var(--space-2);
  }
  h2 {
    flex: 1;
    min-width: 0;
    margin: 0;
    font-size: var(--text-lg);
    overflow-wrap: anywhere;
  }
  .x {
    min-width: 2.75rem;
    font-size: var(--text-xl);
    line-height: 1;
  }
</style>
