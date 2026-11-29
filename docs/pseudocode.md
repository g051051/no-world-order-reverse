# No World Order: readable pseudocode

This is a reading edition of the fingerprinted Windows CD binaries, not recovered source. Start with the hand-written control flow below. For function-by-function detail, open the generated C-like files beside the assembly:

```sh
# From the repository root:
code docs/pseudocode.md evidence/disassembly/NWO.EXE.pseudo.c evidence/disassembly/NWO.DLL.pseudo.c
```

Search the two views for the same address, such as `NWO.DLL +39F4`.
The generated files use descriptive aliases where the routine's role is
established. Ghidra still infers argument lists, locals, types, and
function boundaries. In particular, a Win16 segment:offset pointer is
not an ordinary flat C pointer. The generated files cover *detected
functions*, not every byte of code or data. Use the assembly for
fragments the function detector missed, indirect dispatch, and any
warnings in the generated output. For an address inside a function, such
as decoder branch `+7B3E`, search for the offset alone to find its
inline annotation under the containing routine.

| Generated file | Detected functions emitted | Functions with decompiler warnings |
| --- | ---: | ---: |
| `NWO.EXE.pseudo.c` | 24 of 24 | 1 |
| `NWO.DLL.pseudo.c` | 141 of 141 | 23 |

Recreate the local files with:

```sh
python3 tools/export_nwo_disassembly.py ~/nwo-staging/game --pseudocode
```

The sketches below preserve the important control flow and units, not
register allocation, calling conventions, or every error and resource
cleanup path. Called names are explanatory, not symbols recovered from
the original. **Sketch** marks a summary, not a line-by-line translation.
Addresses are code offsets in NWO.DLL unless prefixed with EXE. See the
[design guide](original-design.md) for the data layouts.

## 1. Launcher and playback loop

**Sketch.** EXE +0018, +0286, +0404, +0754; DLL +2176, +478c.

```text
launcher(loader_state):
    if InitTask(loader_state) fails: terminate
    check_windows_and_dos_versions()
    WaitEvent()
    if InitApp() fails: terminate
    prepare_runtime_arguments_and_environment()
    run_runtime_initializers()
    return far_call(NWO._go, saved_launcher_arguments)

_go(...):
    switch_to_dll_stack()
    run_session(...)

run_session():                                      # +478c
    set_up_windows_session_or_report_initialization_error()
    prepare_range_panel_ramps()
    seed_selector_from_startup_state()
    initialize_selector_tables()
    initialize_preference_store()
    request PLAYING
    while output has not reached PLAYING:
        service_playback()
        poll_input_and_update_cues()
    forever:
        service_playback()                           # +47ec
        poll_input_and_update_cues()                  # +4a20
        dispatch_interface()                         # +5384
```

The multimedia callback at +21a6 increments the 32-bit count every
10 ms. Where callback servicing is enabled, only its outermost
invocation may service the requested PCM work. Temporary nested
callbacks still tick the clock. The recurring foreground loop and the
callback are separate from the Win16 driver's own buffering.

## 2. Choose the next musical sample

**Control flow** from +39f4, +3a6c, +3e9a and +401e. The numeric
operations and order of random draws matter. The local
[portable selector](../tools/nwo_selector.py) is a more precise runnable
expression of the verified selector paths; it is not the native caller,
audio scheduler, or user interface.

```text
choose_next_sample():
    form = draw_current_form()
    if preview has same origin cursor and program
       and preview program and direction still fit these controls:
        adopt preview cursor, fraction, program and raw script sample
    else:
        program = draw_current_program()
        advance raw cursor using current Direction and fractional carry
        raw = script[program][cursor modulo script_length]

    # Preview is a proposed cursor and raw entry, not a cached mixed result.
    future_program = draw_current_program()
    future = advance_from(current cursor and fraction, future_program)
    save preview origin, future cursor, fraction, program and raw sample
    future_sample = refine(future.raw, standard_form, no_history)

    result = refine(raw, form, [future_sample, raw] followed by recent choices)
    prepend result to bounded history
    return result
```

The five producer programs are **arrays of sample IDs**, not instruction
streams. +3e9a draws a numeric Direction; fast settings use fixed-point
advances. For the verified direction arithmetic:

```text
advance(value, cursor, fraction, first, script_length):
    if value < 40:
        if value < 20:
            increment = ((19 - value) * 0x6200 + 0x2800) div 20
        else:
            increment = ((59 - value) * 256) div 20
        (whole, fraction) = quotient_and_remainder(increment + fraction, 256)
        cursor += whole - (1 if first else 0)
    else if value < 60:
        cursor += 0 if first else 1
    else if value >= 80:
        cursor -= 1
    # 60..79 is Hold. Neither Reverse nor the fast settings reverse/speed up PCM.
    if cursor < 0: cursor += script_length
    return (cursor as unsigned 32 bits), fraction
```

**Sketch of the two refinement stages** (+401e; family/phrase search at
+4170, mix search at +43f9). The names “phrase class” and “marker” refer to
catalog fields, not directly measured musical time.

```text
refine(source, form, history):
    repeated = find_recently_repeated_family_phrase_and_mix(history, form)
    winner = source
    best = 0

    for family in source-family-first search order:
        phrase = source.phrase
        if absent in that family or banned by Creative:
            draw a replacement phrase and scan cyclically to an eligible one
        remember that phrase's first row for the second stage
        scale source marker to the number of markers in the new phrase
        if parity differs and the phrase has alternatives:
            adjust one step, reflecting at the ends
        candidate = find row for the resulting family/phrase/marker
        score = 0
        if random_0_to_99() < tempo_fit(candidate): score += 100
        if random_0_to_99() < mood_fit(candidate): score += 50
        if Conservative and family is repeated.family: double score
        if score wins, or ties in the source family: remember candidate

    start = carry proportional position from source run into winning run
    best_mix = scan that run cyclically from start:
        score Mix fit, then apply Form's penalties or repetition bonus
        keep only strictly better scores, so the first positive tie wins

    if the winning run has no positive result:
        walk the related runs within its selected family and phrase
        favor matching marker parity
        if returning to the original marker with no usable match:
            retry that run with a wider Mix range
    return best available row
```

Creative discourages recent repetition; Conservative can favor it.
See [selector parity](selector-reference.md) for the conditions covered
by the comparisons with Win16, and [Form](form.md) for the score rules.

## 3. From selection to audible audio

**Sketch of +47ec.** There are two different queues. Four musical
records hold sample ID, script cursor/pointer and estimated audible
start. The waveform driver gets a separate ring of 60 PCM blocks.

```text
service_playback():
    requested = playing_override_for_demo_or_current_output_state()
    if requested is STOPPED:
        clear pending musical item count
    else if decoder_idle and decoder_frames_remaining == 0
            and no special stop-in-progress flag:
        clear_pending_editor_change_and_erase_lamps()
        item = musical_records[(audible_head + pending_count) & 3]
        pending_count += 1

        if spoken_help_is_queued:
            item.sample = next_one_based_alternate_id - 1
            mark item as alternate
        else if explicit_stop_or_saved_resume_record_is_pending:
            stage the special record
        else:
            item.sample = choose_next_sample()
            save script cursor and script pointer in item

        item.start = queued_audio_ticks()
        if queue clock is not paused: item.start += read_tick()
        stage_sample_for_decoder(item.sample, optional_resume_offset)

    update_timestamp_basis_for_pause_or_resume()
    service_wave_output(requested)
    if requested is PLAYING and a pending item has reached its start:
        raise audible-start cue when appropriate
        pending_count -= 1
        audible_head = (audible_head + 1) & 3
```

An edit takes effect when the next undecided item is chosen, before it
is necessarily audible. At normal quality a waveform block contains
1,890 frames, 50 ms at 37,800 Hz. A full 60-block ring can therefore put
selection almost three seconds ahead of playback. +72a2 also counts
partially prepared and undecoded frames when predicting the audible
time. The reset and refill logic (+75a0, +7648) is separate from that
prediction. Exact device delivery has not been measured.

**Full-quality PCM path:** table lookups +7820/+7842, file positioning
+79a6, decode +7b3e. Only the normal full-quality path is expanded here;
legacy reduced-quality output remains out of scope.

```text
start_block = catalog.start_chunk * 18 + (source_frame div 56)
seek NWO.SND to start_block * 116
initialize per-channel predictor history for the decode start
for each required 116-byte block:
    for pair_offset in [0, 2]:                       # first/second half-block
        for frame in 0..27:
            for channel in [left, right]:
                parameter = block[pair_offset + channel]
                (c1, c2) = predictors[(parameter >> 4) & 3]
                shift = (8 - (parameter & 15)) & 31
                x = signed_byte(block[4 + pair_offset + 4*frame + channel])
                x = signed_word(x << shift)
                y = x + ((c1*newer[channel] + c2*older[channel]) >> 8)
                y = clamp(y, -32768, 32767)
                older[channel], newer[channel] = newer[channel], y
                append signed little-endian PCM sample

predictors = [(0, 0), (240, 0), (460, -208), (392, -220)]
```

The stage and read logic controls the actual frame span; predictor
history persists across blocks of a decode. A resume offset may start
inside a block; the real output code clips the leading and trailing
frames to the requested span and does not emit the final chunk's padding. See [audio storage](audio-storage.md).

## 4. Transport and editor input

**Sketch.** +4fd0, +3ba6, +3cd0, +5384. Unlike a setting edit, a short
theme gesture resets output instead of waiting for a musical boundary.

```text
theme_button(direction):
    wait up to 100 ticks while servicing audio and input
    if released before threshold:
        reset queued output
        restore script cursor and program from latest audible record
        walk script until catalog family changes
        correct landing for current Direction and boundary case
        restart selection and refill output
    else:
        save Direction center and width; force exact Forward or Reverse
        restart from latest audible cursor
        while still held:
            service audio and input
            if current audible item has played at least 250 ticks:
                restart from that item's cursor under scan settings
        restore saved Direction
```

At +595c the editor routes by Flavors, settings, or transport column.
The green controls roll the selection through its choices; the orange
controls bound width to 0–100. At +59a2 an already selected flavor
toggles between the defaults and the current user settings.
Program compares all flavors. At +5ffc, Shift toggles exact Hold with
the saved center and range. Both changes notify the selection pipeline
rather than resetting the output queue. The native visual cues include:

```text
pending_lamps():                                    # +29ba
    ticks = queued_audio_ticks()
    offset = 89 * clamp(ticks - 300, 0, 1000) div 1000
    erase old strokes and draw two seven-pixel strokes
        at symmetric offsets from the panel center

idle_pulse(now, last_input):                        # +4ddc
    return (now - last_input > 100) and ((now & 0x78) == 0)

range_panel():                                      # +2d4e, +309a
    draw a mirrored color ramp for the current width
    rotate labels cyclically with selected value centered
```

## 5. Real-time display and spoken Help

**Sketch.** The Video dispatcher draws a new range choice at eligible
audible item starts when real-time mode is active (+53cf). Values are
Swarm, Title, Editor, Blank, Warp. Only a changed display needs
reinitialization.

```text
Swarm frame (+16a8, +1ad6):
    smooth pointer target and keep four recent targets
    perturb the velocity and lag of one of 48 particles in rotation
    for each particle:
        integrate position by velocity divided by mass
        accelerate toward its delayed target and middle depth
        reflect at the limits, damping horizontal and vertical motion
        draw 3x3 rectangle using depth-scaled RGB
    next repaint eligible five ticks after this repaint

Warp frame (+1e14, +2048):
    smooth pointer motion
    recycle nearest tile when it reaches the front
    for each of 12 tiles, back to front:
        move it toward the camera
        if visible, project its rectangle using inverse depth and pointer offset
        paint with the stored color; compute its next depth-scaled color
    next repaint eligible three ticks after this repaint
```

At +666c Help takes over playback using alternate sample IDs plus
one command list per clip. The command clock starts at the predicted
audible start, not when decoding begins (+49d1, +4ada). Operands and
precise waits are documented in [spoken Help](spoken-help.md).

```text
run_help_commands_for_clip():                       # +4b75
    elapsed = (read_tick() - clip_clock_origin) div 10
    decode one command at a time:
        0: stop until next clip
        1: wait without pressing until its absolute deadline
        2: point to the given control coordinate
        3: hold synthetic left button until its absolute deadline
        4: restore the original target
        5: set a demonstration preset
        6: set a demonstration range
```

## 6. Native settings file

**Sketch.** +69d0, +5e24, +6bc0, +6cca. This is not the format used by
the browser's local settings.

```text
settings_path = WindowsDirectory + "\TRI_NWO.prf"

credits_slot_gesture(slot):
    if held at least 100 ticks:
        encode selected flavor and seven flavor settings in a 34-byte record
        write record at 2 + 34*slot
        write selected slot in the file's leading word
    else if slot exists:
        read and unpack the record at 2 + 34*slot
```

A slot is zero-based in this calculation. The leading word can be
FFFFh for no selected slot. The record saves compact control values
and links, not the decoded PCM or a serialized copy of the Win16 editor.
