<script lang="ts">
  // A name cut to its width with an ellipsis (D357). The full text stays in the DOM, so screen readers read it whole.
  // Only when it is cut (scrollWidth > clientWidth, measured again on every resize through a ResizeObserver) is it
  // focusable and does it show the full name as a tooltip: on hover (a mouse), on focus, and on tap (a tap toggles it;
  // a tap elsewhere or Escape closes it). The tooltip is aria-hidden, as the text is already read; no native title
  // (no tap on the iPhone, no keyboard).
  let { name, excluded = false }: { name: string; excluded?: boolean } = $props();

  let element = $state<HTMLElement | undefined>();
  let box = $state<HTMLElement | undefined>();
  let cut = $state(false);
  let open = $state(false);
  let focused = false;
  let pointer = ''; // the kind of the last pointer press, until its click
  let openAtPress: boolean | undefined;

  function measure(): void {
    if (element) cut = element.scrollWidth > element.clientWidth;
  }

  $effect(() => {
    void name;
    measure();
    if (!element || typeof ResizeObserver === 'undefined') return;
    const observer = new ResizeObserver(() => measure());
    observer.observe(element);
    return () => observer.disconnect();
  });

  function press(event: PointerEvent): void {
    pointer = event.pointerType ?? '';
    openAtPress = open;
  }

  function tap(): void {
    const before = openAtPress ?? open;
    openAtPress = undefined;
    if (pointer !== 'mouse') open = !before;
    pointer = '';
  }
</script>

<svelte:window
  onkeydown={(event) => {
    if (event.key === 'Escape') open = false;
  }}
  onpointerdown={(event) => {
    if (open && box && !box.contains(event.target as Node)) open = false;
  }}
/>

<span class="cut" bind:this={box}>
  <!-- The name is text, not a control: focusable only so a keyboard can read its tooltip; a tap toggles it. -->
  <!-- svelte-ignore a11y_no_noninteractive_tabindex, a11y_click_events_have_key_events, a11y_no_static_element_interactions -->
  <span
    class="cut-name"
    class:excluded
    bind:this={element}
    tabindex={cut ? 0 : undefined}
    onpointerenter={(event) => {
      if (event.pointerType === 'mouse') open = true;
    }}
    onpointerleave={(event) => {
      if (event.pointerType === 'mouse') open = focused;
    }}
    onpointerdown={press}
    onfocus={() => {
      focused = true;
      open = true;
    }}
    onblur={() => {
      focused = false;
      open = false;
    }}
    onclick={tap}>{name}</span
  >
  {#if cut && open}
    <span class="tooltip" role="tooltip" aria-hidden="true">{name}</span>
  {/if}
</span>

<style>
  .cut {
    position: relative;
    display: block;
    min-width: 0;
  }
  .cut-name {
    display: block;
    overflow: hidden;
    white-space: nowrap;
    text-overflow: ellipsis;
    font-weight: 600;
  }
  .cut-name.excluded {
    color: var(--color-text-muted);
    font-weight: 400;
  }
  .tooltip {
    position: absolute;
    top: calc(100% + var(--space-1));
    left: 0;
    z-index: 20;
    max-width: min(24rem, 80vw);
    padding: var(--space-1) var(--space-2);
    border: 1px solid var(--color-border);
    border-radius: var(--radius-sm);
    background: var(--color-text);
    color: var(--color-bg);
    font-size: var(--text-sm);
    white-space: normal;
    pointer-events: none;
  }
</style>
