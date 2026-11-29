// Export code blocks, gap records, and evidence-backed annotations without modifying the Ghidra project.
// @category NoWorldOrder

import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.Address;
import ghidra.program.model.listing.CodeUnit;
import ghidra.program.model.mem.MemoryBlock;
import java.io.PrintWriter;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Locale;
import java.util.Map;
import java.util.TreeMap;

public class ExportNwoListing extends GhidraScript {
    private static boolean fillByte(int value) {
        return value == 0 || value == 0x90;
    }

    @Override
    protected void run() throws Exception {
        String[] args = getScriptArgs();
        if (args.length != 2) throw new IllegalArgumentException("output directory and annotations TSV required");
        String name = currentProgram.getName().toUpperCase(Locale.ROOT);
        if (!name.equals("NWO.EXE") && !name.equals("NWO.DLL")) {
            throw new IllegalArgumentException("Expected NWO.EXE or NWO.DLL, got " + name);
        }
        Path out = Path.of(args[0]);
        Files.createDirectories(out);
        var annotations = new TreeMap<Long, String>();
        for (String line : Files.readAllLines(Path.of(args[1]))) {
            if (line.isBlank() || line.startsWith("#")) continue;
            String[] parts = line.split("\t", 4);
            if (parts.length != 4) throw new IllegalArgumentException("Malformed annotation: " + line);
            if (name.equals(parts[0])) {
                long offset = Integer.parseInt(parts[1], 16);
                if (annotations.put(offset, "[" + parts[2] + "] " + parts[3]) != null) {
                    throw new IllegalArgumentException("Duplicate annotation: " + line);
                }
            }
        }
        // Recover verified anchors skipped by the stock pass: indirect
        // branches, an address-passed callback, and Win16 runtime helpers.
        Address code = currentProgram.getMemory().getBlock("Code1").getStart();
        int[] anchors = name.equals("NWO.DLL")
            ? new int[]{0x0012, 0x002b, 0x0034, 0x0508, 0x088a, 0x0abe, 0x0b07, 0x0bf2,
                        0x0d20, 0x0d3a, 0x0dae, 0x1066, 0x1078, 0x21a6, 0x29b6,
                        0x530e, 0x5360, 0x5366, 0x536c, 0x5372, 0x5378,
                        0x5c9a, 0x5ca0, 0x5ca6, 0x5cac,
                        0x5d86, 0x5d8c, 0x5d92, 0x5d98,
                        0x5dfe, 0x5e04, 0x5e10, 0x5e16, 0x78d4}
            : new int[]{0x01b0, 0x01ba, 0x0486, 0x0564};
        for (int offset : anchors) {
            monitor.checkCancelled();
            Address entry = code.add(offset);
            if (currentProgram.getListing().getInstructionAt(entry) == null && !disassemble(entry)) {
                throw new IllegalStateException("Could not disassemble verified anchor " + Integer.toHexString(offset));
            }
        }
        if (name.equals("NWO.DLL")) {
            // The runtime signature is skipped by the jump at 0047.
            createAsciiString(code.add(0x0049), 3);
            for (int offset = 0x004c; offset < 0x0054; offset += 2) {
                createData(code.add(offset), ghidra.program.model.data.WordDataType.dataType);
            }
            // Word-valued targets of JMP CS:[BX+table], not instructions.
            for (int table : new int[]{0x5354, 0x568e, 0x5c8e, 0x5d7a, 0x5df2}) {
                for (int i = 0; i < 6; ++i) {
                    Address entry = code.add(table + 2 * i);
                    if (currentProgram.getListing().getDefinedDataAt(entry) == null) {
                        createData(entry, ghidra.program.model.data.WordDataType.dataType);
                    }
                }
            }
        }
        var listing = currentProgram.getListing();
        try (var writer = new PrintWriter(Files.newBufferedWriter(out.resolve(name + ".asm")))) {
            writer.println("; " + name + " | SHA-256 " + currentProgram.getExecutableSHA256());
            writer.println("; Windows CD edition. An annotated analysis listing, not reassemblable source.");
            writer.println("; VERIFIED: referenced by documented binary analysis or isolated execution.");
            writer.println("; STRUCTURE: source-backed imports, entries, or observations whose purpose is not fully established.");
            writer.println("; Ghidra labels and inferred functions are automatic, not original source symbols.");
            writer.println("; Unclaimed runs of 00h or 90h are shown as fill, not guessed instructions.");
            writer.println("; Unclassified spans retain their raw bytes; a possible decode is not proof of reachability.");
            writer.println("; Data segments, Windows libraries and artwork resources are outside the code listing.");
            long count = 0, classified = 0, instructionCount = 0;
            int codeBlocks = 0;
            for (MemoryBlock block : currentProgram.getMemory().getBlocks()) {
                if (!block.isExecute() || !block.isInitialized()) continue;
                monitor.checkCancelled();
                ++codeBlocks;
                Address start = block.getStart();
                writer.printf("%n; CODE BLOCK %d %s, %s to %s (%d bytes)%n",
                    codeBlocks, block.getName(), start, block.getEnd(), block.getSize());
                for (long offset = 0; offset < block.getSize();) {
                    monitor.checkCancelled();
                    Address address = start.add(offset);
                    // This release has one code segment per module. Annotations use that segment's offsets.
                    if (codeBlocks == 1 && annotations.containsKey(offset)) {
                        writer.printf("%n; %s +%04X %s%n", name, offset, annotations.get(offset));
                    }
                    CodeUnit unit = listing.getCodeUnitAt(address);
                    var instruction = listing.getInstructionAt(address);
                    if (instruction != null) {
                        var label = currentProgram.getSymbolTable().getPrimarySymbol(address);
                        if (label != null) writer.println(label.getName() + ":");
                        var refs = instruction.getReferencesFrom();
                        var external = new StringBuilder();
                        for (var ref : refs) {
                            if (ref.isExternalReference()) {
                                var symbol = currentProgram.getSymbolTable().getSymbol(ref);
                                if (symbol != null) external.append(" ; ").append(symbol.getName(true));
                            }
                        }
                        writer.printf("%s  %-46s%s%n", address, instruction, external);
                        offset += instruction.getLength();
                        classified += instruction.getLength();
                        ++instructionCount;
                    } else {
                        long end = offset + 1;
                        String kind = "unclassified";
                        if (unit instanceof ghidra.program.model.listing.Data datum && datum.isDefined()) {
                            end = offset + unit.getLength();
                            kind = "data: " + datum.getDataType().getName();
                            classified += end - offset;
                        } else {
                            int value = currentProgram.getMemory().getByte(address) & 0xff;
                            boolean isFill = fillByte(value);
                            var raw = new StringBuilder(String.format("%02x", value));
                            while (end < block.getSize() && (codeBlocks != 1 || !annotations.containsKey(end))
                                    && listing.getInstructionContaining(start.add(end)) == null
                                    && listing.getDefinedDataContaining(start.add(end)) == null) {
                                int next = currentProgram.getMemory().getByte(start.add(end)) & 0xff;
                                isFill &= next == value;
                                raw.append(String.format(" %02x", next));
                                ++end;
                            }
                            if (isFill) {
                                kind = String.format("fill: %02xh", value);
                                classified += end - offset;
                            } else {
                                kind = "unclassified: " + raw;
                            }
                        }
                        writer.printf("%s..%s  ; [%s, %d byte(s)]%n",
                            address, start.add(end - 1), kind, end - offset);
                        offset = end;
                    }
                }
                count += block.getSize();
            }
            if (codeBlocks == 0) throw new IllegalStateException("No executable blocks found for " + name);
            writer.printf("%n; %d code block(s), %d bytes covered, %d instructions, %d bytes unclassified.%n",
                codeBlocks, count, instructionCount, count - classified);
            println("NWO export " + name + ": " + count + " bytes covered, " + instructionCount + " instructions");
        }
    }
}
