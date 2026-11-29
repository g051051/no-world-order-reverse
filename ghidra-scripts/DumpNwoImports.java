// Reports Ghidra's external symbols without running the imported program.
// @category NoWorldOrder
import ghidra.app.script.GhidraScript;
import ghidra.program.model.symbol.ExternalLocation;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

public class DumpNwoImports extends GhidraScript {
    @Override
    protected void run() {
        var manager = currentProgram.getExternalManager();
        println("NWO_PROGRAM\t" + currentProgram.getName() + "\t"
            + currentProgram.getExecutableFormat() + "\t"
            + currentProgram.getLanguageID() + "\t"
            + currentProgram.getCompilerSpec().getCompilerSpecID());
        List<String> rows = new ArrayList<>();
        for (String library : manager.getExternalLibraryNames()) {
            var locations = manager.getExternalLocations(library);
            while (locations.hasNext()) {
                ExternalLocation location = locations.next();
                String original = location.getOriginalImportedName();
                rows.add(library + "\t" + location.getLabel() + "\t"
                    + (original == null ? "" : original));
            }
        }
        Collections.sort(rows);
        for (String row : rows) {
            println("NWO_IMPORT\t" + currentProgram.getName() + "\t" + row);
        }
        println("NWO_IMPORT_COUNT\t" + currentProgram.getName() + "\t" + rows.size());
    }
}
