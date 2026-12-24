package org.jpy;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertTrue;
import static org.junit.Assume.assumeTrue;

import java.io.File;
import org.junit.Rule;
import org.junit.Test;
import org.junit.rules.TemporaryFolder;

public class PyLibLoadTest {

    @Rule
    public TemporaryFolder folder = new TemporaryFolder();

    public static class LoadPyLib {
        public static void main(String[] args) {
            try {
                PyLib.dummyMethodForInitialization();
            } catch (UnsatisfiedLinkError e) {
                System.out.println("LoadPyLib: " + e.getMessage());
            }
        }
    }

    /**
     * On Windows, a Python library that cannot be loaded only causes a warning, and jpy goes on to load its own library.
     * That one is missing here, so the final error must name it.
     */
    @Test
    public void badPythonLibIsOnlyAWarningOnWindows() throws Exception {
        assumeTrue("Windows only", System.getProperty("os.name").toLowerCase().contains("windows"));

        File pythonLib = folder.newFile("bad-python.dll");
        File jpyLib = new File(folder.getRoot(), "missing-jpy.pyd");
        String java = System.getProperty("java.home") + File.separator + "bin" + File.separator + "java";
        Process process = new ProcessBuilder(java, "-Djpy.config=",
                "-Djpy.pythonLib=" + pythonLib, "-Djpy.jpyLib=" + jpyLib,
                "-cp", System.getProperty("java.class.path"), LoadPyLib.class.getName())
                .directory(folder.newFolder())
                .redirectErrorStream(true)
                .start();
        String output = new String(process.getInputStream().readAllBytes());
        assertEquals(output, 0, process.waitFor());
        assertTrue(output, output.contains("Failed to load Python shared library '" + pythonLib));
        assertTrue(output, output.matches("(?s).*LoadPyLib: .*missing-jpy\\.pyd.*"));
    }
}
