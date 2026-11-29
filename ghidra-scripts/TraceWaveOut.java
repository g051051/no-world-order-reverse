// Locates ordinal imports using applied NE fixups, not external-symbol references.
// @category NoWorldOrder
import ghidra.app.script.GhidraScript;
import java.util.Map;

public class TraceWaveOut extends GhidraScript {
    private static final Map<Integer,String> MEDIA = Map.of(404,"waveOutOpen",408,"waveOutWrite");
    private static final Map<Integer,String> FILE = Map.of(84,"_llseek",85,"_lopen",349,"_hread");

    @Override
    protected void run() {
        String[] args = getScriptArgs();
        int mediaModule = Integer.parseInt(args[0]);
        int kernelModule = Integer.parseInt(args[1]);
        var listing = currentProgram.getListing();
        var relocations = currentProgram.getRelocationTable().getRelocations();
        while (relocations.hasNext() && !monitor.isCancelled()) {
            var fixup = relocations.next();
            long[] values = fixup.getValues();
            // NeLoader stores [source type, flags, source offset, target module, target offset].
            // Flags low bits 1 denote an import by ordinal.
            if (values.length != 5 || (values[1] & 3) != 1) continue;
            int module = (int) values[3] & 0xffff;
            int ordinal = (int) values[4] & 0xffff;
            String name = module == mediaModule ? MEDIA.get(ordinal)
                : module == kernelModule ? FILE.get(ordinal) : null;
            if (name == null) continue;
            var where = fixup.getAddress();
            var at = listing.getInstructionContaining(where);
            println("NWO_FIXUP\t" + name + "\t" + where + "\t"
                + fixup.getStatus() + "\t" + (at == null ? "" : at.getAddress() + "\t" + at));
            if (!name.equals("waveOutOpen") || at == null) continue;
            var before = at.getPrevious();
            for (int i = 0; i < 24 && before != null; i++, before = before.getPrevious()) {
                println("NWO_WAVEOPEN_CONTEXT\t" + before.getAddress() + "\t" + before);
            }
        }
    }
}
