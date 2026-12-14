import org.jpy.PyInputMode;
import org.jpy.PyLib;
import org.jpy.PyObject;

/**
 * Java-first check of a two-backend jpy install: starts Python from the jpy jar on the class path,
 * with jpy.jpyLib and friends from -Djpy.config, and prints which jpy module Python loaded.
 * Run as: java [--enable-native-access=ALL-UNNAMED] -cp <one jpy jar> -Djpy.config=<file> JavaFirst.java
 */
public class JavaFirst {
    public static void main(String[] args) {
        PyLib.startPython();
        PyObject file = PyObject.executeCode("__import__('jpy').__file__", PyInputMode.EXPRESSION);
        PyObject length = PyObject.executeCode(
                "__import__('jpy').get_type('java.lang.String')('hello').length()", PyInputMode.EXPRESSION);
        System.out.println("jpyLib " + PyLib.getDllFilePath());
        System.out.println("python jpy " + file.getStringValue() + "  -> " + length.getIntValue());
    }
}
