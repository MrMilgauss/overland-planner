<script lang="ts">
  // A name cut to its width with an ellipsis (D357). The full text stays in the DOM, so screen readers read it whole.
  // Only when it is cut (scrollWidth > clientWidth, measured again on every resize through a ResizeObserver) is it
  // focusable and does it show the full name as a tooltip: on hover (a mouse), on focus, and on tap (a tap toggles it;
  // a tap elsewhere or Escape closes it). The tooltip is aria-hidden, as the text is already read; no native title
  // (no tap on the iPhone, no keyboard).
  import { TapTip } from './tapTip.svelte';

  let { name, excluded = false }: { name: string; excluded?: boolean } = $props();

  let element = $state<HTMLElement | undefined>();
  let box = $state<HTMLElement | undefined>();
  let cut = $state(false);
  const tip = new TapTip();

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
</script>

<svelte:window onkeydown={tip.key} onpointerdown={(event) => tip.elsewhere(event, box)} />

<span class="cut" bind:this={box}>
  <!-- The name is text, not a control: focusable only so a keyboard can read its tooltip; a tap toggles it. -->
  <!-- svelte-ignore a11y_no_noninteractive_tabindex, a11y_click_events_have_key_events, a11y_no_static_element_interactions -->
  <span
    class="cut-name"
    class:excluded
    bind:this={element}
    tabindex={cut ? 0 : undefined}
    onpointerenter={tip.enter}
    onpointerleave={tip.leave}
    onpointerdown={tip.press}
    onfocus={tip.focus}
    onblur={tip.blur}
    onclick={tip.tap}>{name}</span
  >
  {#if cut && tip.open}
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
