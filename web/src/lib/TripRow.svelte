<script lang="ts">
  // One row of the trip grid (D357, the D343 sketch): a CSS grid [type] [name] [status] [in/out] [S] [E] [bin], one
  // line 44 px high; nothing wraps or opens below it. TripList keeps the data and the calls; this only draws and says
  // what was pressed. The tooltips are role="tooltip" elements, each the accessible description of its control, shown
  // on hover and on focus (an aria-disabled control stays focusable, so its reason shows); never the native title. The
  // status icon is not a control: focusable and tappable, its tooltip opens on hover, focus and tap (TapTip, as CutName).
  // Read-only (a plan is being made): the four buttons are not drawn and the cells stay, so the columns do not move.
  // The name is a button opening the item's details when the list gives `onopen` (D399). An item with an open import
  // warning shows the amber "Check this: {first warning}" icon in the status slot, only when neither "Not reached" nor
  // "Outside the road map" is shown (they win); the row never grows (D343).
  // A town the planner added (D40) carries the mark beside its name and is the one row of a planned trip with a
  // button, the bin, because deleting it is the only thing the owner may do with it; it never draws the in/out circle
  // nor the S and E discs, in any state: the plan owns which towns it holds, and the Start and the End are the owner's.
  import { tick } from 'svelte';
  import CutName from './CutName.svelte';
  import TripIcons from './TripIcons.svelte';
  import { TapTip } from './tapTip.svelte';
  import type { Item } from './api';

  type Role = 'start' | 'end';
  type RoleState = 'saved' | 'pending' | null;
  let {
    item,
    anchor = false,
    start = null,
    end = null,
    status = null,
    readonly = false,
    selecting = false,
    ticked = false,
    ontoggle,
    onrole,
    onremove,
    ontick,
    onopen,
  }: {
    item: Item;
    /** Saved as Start or End, or chosen as one and not saved yet: always in the plan (the lock, no tick box). */
    anchor?: boolean;
    start?: RoleState;
    end?: RoleState;
    /** The one status icon: "Not reached" wins over "Outside the road map". */
    status?: 'unreached' | 'outside' | null;
    readonly?: boolean;
    selecting?: boolean;
    ticked?: boolean;
    ontoggle?: () => void;
    onrole?: (role: Role) => void;
    /** Takes the item off the trip; false when the planner refused (the question closes on the bin). */
    onremove?: () => Promise<boolean>;
    ontick?: () => void;
    /** Opens the item's details (from its name). */
    onopen?: () => void;
  } = $props();

  const ANCHOR_LINE =
    'Start and End are always in the plan. Set another Start or End to exclude this one.';
  const PLANNER_MARK = 'added by the planner';
  const STATUS = {
    unreached: { label: 'Not reached', icon: 'unreached' },
    outside: { label: 'Outside the road map', icon: 'outside' },
  } as const;
  const firstWarning = $derived(item.warnings?.[0]?.text);
  /** The one icon of the status slot: "Not reached" wins, then "Outside the road map", then the first warning. */
  const shown = $derived(
    status
      ? { kind: status as string, ...STATUS[status] }
      : firstWarning
        ? { kind: 'warning', label: `Check this: ${firstWarning}`, icon: 'warning' as const }
        : null,
  );

  const uid = $props.id();
  let asking = $state(false);
  let removing = $state(false);
  let bin = $state<HTMLButtonElement | undefined>();
  let keep = $state<HTMLButtonElement | undefined>();
  let statusCell = $state<HTMLElement | undefined>();
  const statusTip = new TapTip();

  const isTrail = $derived(item.type === 'track');
  /** A town the planner added: no in/out circle, no disc, and the bin even while the trip is planned (D40). */
  const byPlanner = $derived(item.added_by_planner === true);
  const choices = $derived(!readonly && !byPlanner);
  const removable = $derived(!readonly || byPlanner);
  const discs = $derived(
    (['start', 'end'] as Role[]).map((role) => {
      const state = role === 'start' ? start : end;
      const word = role === 'start' ? 'Start' : 'End';
      const other = role === 'start' ? 'an End' : 'a Start';
      const tip = isTrail
        ? `Only a place can be the ${role}`
        : state === 'pending'
          ? `${word}, not saved yet: choose ${other} too`
          : state === 'saved'
            ? `This is the ${role}`
            : `Make this the ${role}`;
      return { role, word, state, tip, letter: word[0] };
    }),
  );

  async function ask(): Promise<void> {
    asking = true;
    await tick();
    keep?.focus();
  }

  async function keepIt(): Promise<void> {
    asking = false;
    await tick();
    bin?.focus();
  }

  async function confirm(): Promise<void> {
    if (removing) return;
    removing = true;
    const gone = (await onremove?.()) ?? false;
    removing = false;
    if (!gone) await keepIt();
  }
</script>

<svelte:window
  onkeydown={statusTip.key}
  onpointerdown={(event) => statusTip.elsewhere(event, statusCell)}
/>

<li class="row" data-item-id={item.id}>
  <span class="cell type" data-cell="type">
    {#if selecting && !readonly && !anchor}
      <input
        type="checkbox"
        aria-label={`Select ${item.name}`}
        checked={ticked}
        onchange={() => ontick?.()}
      />
    {:else}
      <span class="tag" class:trail={isTrail} role="img" aria-label={isTrail ? 'Trail' : 'Place'}>
        <TripIcons name={isTrail ? 'trail' : 'place'} />
      </span>
    {/if}
  </span>
  <span class="cell name" data-cell="name">
    <CutName name={item.name} excluded={!item.included} {onopen} />
    {#if byPlanner}
      <span class="planner">{PLANNER_MARK}</span>
    {/if}
  </span>
  <span class="cell status" data-cell="status" bind:this={statusCell}>
    {#if shown}
      <!-- An icon, not a control: focusable only so a keyboard can read its tooltip; a tap toggles it (as CutName). -->
      <!-- svelte-ignore a11y_no_noninteractive_tabindex, a11y_click_events_have_key_events, a11y_no_noninteractive_element_interactions -->
      <span
        class={`status-icon ${shown.kind}`}
        role="img"
        aria-label={shown.label}
        tabindex="0"
        onpointerenter={statusTip.enter}
        onpointerleave={statusTip.leave}
        onpointerdown={statusTip.press}
        onfocus={statusTip.focus}
        onblur={statusTip.blur}
        onclick={statusTip.tap}
      >
        <TripIcons name={shown.icon} />
      </span>
      {#if statusTip.open}
        <span
          class="tip open"
          class:wide={shown.kind === 'warning'}
          role="tooltip"
          aria-hidden="true"
        >
          {shown.label}
        </span>
      {/if}
    {/if}
  </span>
  <span class="cell" data-cell="inout">
    {#if choices}
      {#if anchor}
        <button
          type="button"
          class="icon-button"
          aria-disabled="true"
          aria-label={`${item.name}: always in the plan`}
          aria-describedby={`${uid}-inout`}
          onclick={(event) => event.currentTarget.focus()}
        >
          <TripIcons name="lock" />
        </button>
        <span class="tip wide" role="tooltip" id={`${uid}-inout`}>{ANCHOR_LINE}</span>
      {:else}
        <button
          type="button"
          class="icon-button in-out"
          aria-pressed={item.included}
          aria-label={`In plan: ${item.name}`}
          aria-describedby={`${uid}-inout`}
          onclick={() => ontoggle?.()}
        >
          <TripIcons name={item.included ? 'in' : 'out'} />
        </button>
        <span class="tip" role="tooltip" id={`${uid}-inout`}>
          {item.included ? 'Exclude from the plan' : 'Include in the plan'}
        </span>
      {/if}
    {/if}
  </span>
  {#each discs as disc (disc.role)}
    <span class="cell" data-cell={disc.role}>
      {#if choices}
        <button
          type="button"
          class="icon-button disc-button"
          aria-pressed={disc.state !== null}
          aria-disabled={isTrail ? 'true' : undefined}
          data-pending={disc.state === 'pending' ? 'true' : undefined}
          aria-label={`${disc.word}: ${item.name}`}
          aria-describedby={`${uid}-${disc.role}`}
          onclick={(event) => {
            event.currentTarget.focus(); // kept on the disc when the circle turns into the lock
            if (!isTrail && disc.state === null) onrole?.(disc.role);
          }}
        >
          <span class="disc" aria-hidden="true">{disc.letter}</span>
        </button>
        <span class="tip" role="tooltip" id={`${uid}-${disc.role}`}>{disc.tip}</span>
      {/if}
    </span>
  {/each}
  <span class="cell" data-cell="bin">
    {#if removable}
      <button
        type="button"
        class="icon-button"
        bind:this={bin}
        data-bin
        aria-label={`Remove ${item.name}`}
        aria-describedby={`${uid}-bin`}
        onclick={ask}
      >
        <TripIcons name="bin" />
      </button>
      <span class="tip" role="tooltip" id={`${uid}-bin`}>Remove from the trip</span>
      {#if asking}
        <!-- svelte-ignore a11y_no_static_element_interactions -->
        <span
          class="asking"
          onkeydown={(event) => {
            if (event.key === 'Escape') keepIt();
          }}
        >
          <span>Remove?</span>
          <button
            type="button"
            class="icon-button yes"
            disabled={removing}
            aria-label={`Remove ${item.name}: yes`}
            onclick={confirm}
          >
            <TripIcons name="yes" />
          </button>
          <button
            type="button"
            class="icon-button"
            bind:this={keep}
            disabled={removing}
            aria-label={`Keep ${item.name}`}
            onclick={keepIt}
          >
            <TripIcons name="keep" />
          </button>
        </span>
      {/if}
    {/if}
  </span>
</li>

<style>
  .row {
    --button-w: 32px;
    --button-h: 32px;
    position: relative;
    display: grid;
    grid-template-columns: 32px minmax(0, 1fr) 28px repeat(4, var(--button-w));
    align-items: center;
    gap: var(--space-1);
    box-sizing: border-box;
    height: 44px;
    border-bottom: 1px solid var(--color-border);
    white-space: nowrap;
  }
  @media (pointer: coarse) {
    .row {
      --button-w: 36px;
      --button-h: 40px;
    }
  }
  .cell {
    position: relative;
    display: flex;
    align-items: center;
    justify-content: center;
    min-width: 0;
    height: 100%;
  }
  .cell.name {
    display: block;
    align-self: center;
    height: auto;
  }
  /* The planner's mark, beside the name on the same line: it never makes the row grow (D343). */
  .planner {
    margin-left: var(--space-1);
    color: var(--color-text-muted);
    font-size: 0.75rem;
    white-space: nowrap;
  }
  .tag,
  .status-icon {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 24px;
    height: 24px;
    border-radius: var(--radius-sm);
  }
  .tag {
    background: var(--color-info-bg);
    color: var(--color-info-fg);
  }
  .tag.trail {
    background: var(--color-success-bg);
    color: var(--color-success-fg);
  }
  .status-icon {
    width: 22px;
    height: 22px;
  }
  .status-icon.outside,
  .status-icon.warning {
    color: var(--color-warning-fg);
  }
  .status-icon.unreached {
    color: var(--color-danger-fg);
  }
  input[type='checkbox'] {
    width: 20px;
    height: 20px;
    min-height: 0;
    margin: 0;
    padding: 0;
  }
  .icon-button {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: var(--button-w);
    height: var(--button-h);
    min-width: 0;
    min-height: 0;
    padding: 0;
    border: 0;
    border-radius: var(--radius-sm);
    background: transparent;
    color: var(--color-text);
  }
  .icon-button:hover {
    background: var(--color-surface);
  }
  .icon-button[aria-disabled='true'] {
    color: var(--color-text-muted);
    cursor: not-allowed;
  }
  .icon-button[aria-pressed='true'],
  .icon-button[aria-pressed='true']:hover {
    background: transparent;
    color: var(--color-text);
  }
  .in-out[aria-pressed='true'] {
    color: var(--color-success-fg);
  }
  .in-out[aria-pressed='false'] {
    color: var(--color-text-muted);
  }
  .disc {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    box-sizing: border-box;
    width: 20px;
    height: 20px;
    border: 1.5px solid currentColor;
    border-radius: 50%;
    font-size: 0.6875rem;
    font-weight: 700;
    line-height: 1;
  }
  .disc-button[aria-pressed='true'] .disc {
    border-color: var(--color-accent);
    background: var(--color-accent);
    color: var(--color-on-accent);
  }
  .disc-button[data-pending='true'] .disc {
    background: linear-gradient(90deg, var(--color-accent) 50%, var(--color-bg) 50%);
    color: var(--color-text);
  }
  .yes {
    color: var(--color-danger-fg);
  }
  /* "Remove?" with yes and Keep, over the four buttons' cells: the row keeps its size. */
  .asking {
    position: absolute;
    top: 0;
    right: 0;
    bottom: 0;
    z-index: 5;
    display: flex;
    align-items: center;
    gap: var(--space-1);
    padding-left: var(--space-2);
    background: var(--color-bg);
    font-size: var(--text-sm);
    font-weight: 600;
  }
  .tip {
    display: none;
    position: absolute;
    top: calc(100% + var(--space-1));
    right: 0;
    z-index: 20;
    padding: var(--space-1) var(--space-2);
    border: 1px solid var(--color-border);
    border-radius: var(--radius-sm);
    background: var(--color-text);
    color: var(--color-bg);
    font-size: var(--text-sm);
    font-weight: 400;
    white-space: nowrap;
    pointer-events: none;
  }
  .tip.wide {
    width: 16rem;
    white-space: normal;
  }
  .cell:hover > .tip,
  .cell:focus-within > .tip,
  .tip.open {
    display: block;
  }
  .cell:has(.asking) > .tip {
    display: none;
  }
</style>
