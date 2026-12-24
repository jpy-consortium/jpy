import java.lang.foreign.FunctionDescriptor;
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodType;
import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;

/**
 * Compares the FFM jpy's hand-written downcall handles with the descriptors jextract generates
 * from one Python version's headers. Run by ffm/jextract_check.py, once per Python version, with
 * that version's libpython as jpy.pythonLib so the bridge's handles can be created.
 *
 * Usage: SignatureCheck <declarations.tsv> <header class>...
 * Each TSV line: owner class (in org.jpy.ffm), field name, C symbols (comma separated; an optional
 * handle may name several). Header classes are searched in order for a "<symbol>$descriptor" method.
 */
public final class SignatureCheck {

    public static void main(String[] args) throws Exception {
        // jextract's generated "$descriptor" methods also look the symbol up through
        // SymbolLookup.loaderLookup(), and fail unless this class loader has loaded libpython.
        System.load(System.getProperty("jpy.pythonLib"));
        List<Class<?>> headers = new ArrayList<>();
        for (int i = 1; i < args.length; i++) {
            headers.add(Class.forName(args[i]));
        }
        int checked = 0, mismatched = 0, notInHeaders = 0, notInLibrary = 0;
        for (String line : Files.readAllLines(Path.of(args[0]))) {
            if (line.isBlank()) {
                continue;
            }
            String[] cols = line.split("\t");
            String owner = cols[0], fieldName = cols[1];
            String[] symbols = cols[2].split(",");
            Field field = Class.forName("org.jpy.ffm." + owner).getDeclaredField(fieldName);
            field.setAccessible(true);
            MethodHandle ours = (MethodHandle) field.get(null);
            if (ours == null) {
                // An optional handle whose symbols this libpython does not export.
                System.out.printf("  skip      %-28s not exported by this libpython%n", String.join("|", symbols));
                notInLibrary++;
                continue;
            }
            String symbol = null;
            FunctionDescriptor theirs = null;
            for (String s : symbols) {
                theirs = descriptor(headers, s);
                if (theirs != null) {
                    symbol = s;
                    break;
                }
            }
            if (theirs == null) {
                System.out.printf("  absent    %-28s no exported function in these headers (macro, inline or private)%n",
                        String.join("|", symbols));
                notInHeaders++;
                continue;
            }
            MethodType expected = theirs.toMethodType();
            checked++;
            if (!expected.equals(ours.type())) {
                mismatched++;
                System.out.printf("  MISMATCH  %-28s ours %s, headers %s%n", symbol, ours.type(), expected);
            }
        }
        System.out.printf("  %d checked, %d mismatched, %d not in the headers, %d not in this libpython%n",
                checked, mismatched, notInHeaders, notInLibrary);
        System.exit(mismatched == 0 ? 0 : 1);
    }

    private static FunctionDescriptor descriptor(List<Class<?>> headers, String symbol) throws Exception {
        for (Class<?> h : headers) {
            try {
                Method m = h.getMethod(symbol + "$descriptor");
                return (FunctionDescriptor) m.invoke(null);
            } catch (NoSuchMethodException e) {
                // not generated from this header view
            }
        }
        return null;
    }

    private SignatureCheck() {
    }
}
