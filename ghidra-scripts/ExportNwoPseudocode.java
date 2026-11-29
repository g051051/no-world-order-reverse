// Export an address-indexed Ghidra decompilation of the fingerprinted Windows CD binaries.
// @category NoWorldOrder

import ghidra.app.decompiler.DecompInterface;
import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.Address;
import ghidra.program.model.symbol.SourceType;
import java.io.PrintWriter;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Locale;
import java.util.Map;
import java.util.TreeMap;

import static java.util.Map.entry;

public class ExportNwoPseudocode extends GhidraScript {
    // Descriptive aliases for verified routines, not original symbols.
    // Only rename when the analysis actually recovered a function at that entry.
    private static final Map<Integer, String> EXE_NAMES = Map.ofEntries(
        entry(0x0286, "build_launcher_arguments"),
        entry(0x0404, "build_runtime_environment"),
        entry(0x0754, "call_game_dll")
    );
    private static final Map<Integer, String> DLL_NAMES = Map.ofEntries(
        entry(0x1430, "init_swarm"), entry(0x16a8, "update_swarm"),
        entry(0x1bea, "init_warp"), entry(0x1c50, "init_warp_tile"),
        entry(0x1e14, "update_warp"), entry(0x21a6, "multimedia_timer_callback"),
        entry(0x29ba, "draw_pending_change"), entry(0x2b30, "read_tick"),
        entry(0x2d4e, "redraw_flavor_panel"), entry(0x309a, "build_range_ramps"),
        entry(0x37a6, "init_sample_selector"), entry(0x39f4, "choose_next_sample"),
        entry(0x3a6c, "advance_or_reuse_preview"), entry(0x3ba6, "skip_next_theme"),
        entry(0x3cd0, "skip_previous_theme"), entry(0x3e9a, "advance_direction_cursor"),
        entry(0x401e, "refine_sample_choice"), entry(0x478c, "run_session"),
        entry(0x47ec, "service_playback"), entry(0x4a20, "poll_input_and_update_cues"),
        entry(0x4fd0, "handle_theme_transport"), entry(0x5384, "dispatch_interface"),
        entry(0x666c, "start_spoken_help"), entry(0x69d0, "open_settings_store"),
        entry(0x6bc0, "recall_settings_slot"), entry(0x6cca, "save_settings_slot"),
        entry(0x6dc6, "draw_range_choice"), entry(0x7034, "range_weight"),
        entry(0x72a2, "queued_audio_ticks"), entry(0x72f0, "open_wave_output"),
        entry(0x74f6, "close_wave_output"), entry(0x75a0, "reset_wave_output"),
        entry(0x7648, "service_wave_output"), entry(0x780a, "stage_sample"),
        entry(0x78d6, "pump_pcm")
    );

    private static final Map<Integer, String> DLL_DATA_NAMES = Map.ofEntries(
        entry(0xcc7a, "active_editor_context"), entry(0xcc7c, "comparison_editor_context"),
        entry(0xdf22, "multimedia_ticks"), entry(0xe85a, "musical_records"),
        entry(0xe8a0, "audible_head"), entry(0xe8a2, "pending_item_count"),
        entry(0xe8a4, "audible_start_cue"), entry(0xe8d6, "settings_change_pending"),
        entry(0xecf6, "wave_headers"), entry(0xf638, "current_script"),
        entry(0xf64a, "actual_output_state"), entry(0xf64c, "staged_sample_id"),
        entry(0xf64e, "decoder_busy"), entry(0xf650, "decoder_frames_remaining"),
        entry(0xf660, "direction_fraction"), entry(0xf6fa, "script_cursor")
    );

    @Override
    protected void run() throws Exception {
        String[] args = getScriptArgs();
        if (args.length != 2) throw new IllegalArgumentException("output directory and annotations TSV required");
        String name = currentProgram.getName().toUpperCase(Locale.ROOT);
        var block = currentProgram.getMemory().getBlock("Code1");
        Address base = block.getStart();
        var notes = new TreeMap<Integer, String>();
        for (String line : Files.readAllLines(Path.of(args[1]))) {
            if (line.isBlank() || line.startsWith("#")) continue;
            String[] parts = line.split("\t", 4);
            if (name.equals(parts[0])) notes.put(Integer.parseInt(parts[1], 16),
                                                 parts[2] + ": " + parts[3]);
        }

        var fm = currentProgram.getFunctionManager();
        var names = name.equals("NWO.EXE") ? EXE_NAMES : DLL_NAMES;
        for (var alias : names.entrySet()) {
            var fn = fm.getFunctionAt(base.add(alias.getKey()));
            if (fn != null) fn.setName(alias.getValue(), SourceType.USER_DEFINED);
        }

        if (name.equals("NWO.DLL")) {
            // 1010 is the data selector assigned by the NE loader to the
            // fingerprinted build, as seen in the companion assembly.
            Address data = currentProgram.getAddressFactory().getAddress("1010:0000");
            if (data == null || !currentProgram.getMemory().contains(data)) {
                throw new IllegalStateException("Expected DLL data segment not found");
            }
            for (var alias : DLL_DATA_NAMES.entrySet()) {
                createLabel(data.add(alias.getKey()), alias.getValue(), true);
            }
        }

        var decompiler = new DecompInterface();
        try (var writer = new PrintWriter(Files.newBufferedWriter(Path.of(args[0], name + ".pseudo.c")))) {
            writer.printf("/* %s | SHA-256 %s%n", name, currentProgram.getExecutableSHA256());
            writer.println(" * Ghidra C-like pseudocode, not original source or compilable C.");
            writer.println(" * Descriptive function and data names are analysis aliases, not original symbols.");
            writer.println(" * Types, signatures, segmented pointers and indirect branches may be wrong.");
            writer.println(" * See docs/pseudocode.md and the companion .asm when the output is ambiguous.");
            writer.println(" */");
            if (!decompiler.openProgram(currentProgram)) {
                throw new IllegalStateException(decompiler.getLastMessage());
            }
            int total = 0, shown = 0, incomplete = 0;
            var functions = fm.getFunctions(true);
            while (functions.hasNext()) {
                monitor.checkCancelled();
                var fn = functions.next();
                Address address = fn.getEntryPoint();
                if (!block.contains(address)) continue;
                int offset = (int) address.subtract(base);
                ++total;
                writer.printf("%n/* %s +%04X | %s%n", name, offset, fn.getName());
                for (var note : notes.subMap(offset, true,
                                             (int) fn.getBody().getMaxAddress().subtract(base), true).entrySet()) {
                    if (fn.getBody().contains(base.add(note.getKey()))) {
                        writer.printf(" * +%04X %s%n", note.getKey(), note.getValue().replace("*/", "* /"));
                    }
                }
                writer.println(" */");
                var result = decompiler.decompileFunction(fn, 12, monitor);
                var code = result.getDecompiledFunction();
                if (result.decompileCompleted() && code != null) {
                    String body = code.getC();
                    String diagnostic = result.getErrorMessage();
                    writer.println(body);
                    ++shown;
                    if (body.contains("/* WARNING") || (diagnostic != null && !diagnostic.isBlank())) {
                        ++incomplete;
                    }
                    if (diagnostic != null && !diagnostic.isBlank()) {
                        writer.printf("/* Decompiler diagnostic: %s */%n",
                            diagnostic.strip().replace("*/", "* /"));
                    }
                } else {
                    writer.printf("/* No pseudocode for this function: %s. See assembly at +%04X. */%n",
                        result.getErrorMessage().strip().replace("*/", "* /"), offset);
                }
            }
            writer.printf("%n/* Functions: %d discovered, %d emitted, %d emitted with diagnostics. */%n",
                total, shown, incomplete);
            println("NWO pseudocode " + name + ": " + total + " functions, " + shown + " emitted, "
                + incomplete + " emitted with diagnostics");
        } finally {
            decompiler.dispose();
        }
    }
}
