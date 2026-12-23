package org.jpy;

import static org.junit.Assert.assertEquals;

import java.io.File;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import org.junit.Rule;
import org.junit.Test;
import org.junit.rules.TemporaryFolder;

public class PyLibConfigTest {

    private static final String KEY = "jpy.test.path";
    private static final String NON_ASCII = "J\u00f6rg";

    @Rule
    public TemporaryFolder folder = new TemporaryFolder();

    /**
     * Prints the configured value as code points, so the output does not depend on the console encoding.
     */
    public static class PrintProperty {
        public static void main(String[] args) {
            PyLibConfig.getProperty(KEY, true).chars().forEach(c -> System.out.print(c + " "));
        }
    }

    @Test
    public void configFileIsReadAsUtf8() throws Exception {
        Path config = folder.newFile("test.properties").toPath();
        Files.write(config, (KEY + " = " + NON_ASCII).getBytes(StandardCharsets.UTF_8));
        assertPropertyReadBack("-Djpy.config=" + config, System.getProperty("java.class.path"));
    }

    @Test
    public void configResourceIsReadAsUtf8() throws Exception {
        Path config = folder.newFile("jpyconfig.properties").toPath();
        Files.write(config, (KEY + " = " + NON_ASCII).getBytes(StandardCharsets.UTF_8));
        assertPropertyReadBack("-Djpy.config=",
                folder.getRoot() + File.pathSeparator + System.getProperty("java.class.path"));
    }

    // Uses a new JVM because PyLibConfig loads its files once, and to set a default encoding other than UTF-8.
    private void assertPropertyReadBack(String configOption, String classPath) throws Exception {
        String java = System.getProperty("java.home") + File.separator + "bin" + File.separator + "java";
        Process process = new ProcessBuilder(java, "-Dfile.encoding=ISO-8859-1", configOption,
                "-cp", classPath, PrintProperty.class.getName())
                .directory(folder.newFolder())
                .redirectError(ProcessBuilder.Redirect.INHERIT)
                .start();
        String output = new String(process.getInputStream().readAllBytes(), StandardCharsets.US_ASCII);
        assertEquals(0, process.waitFor());

        StringBuilder expected = new StringBuilder();
        NON_ASCII.chars().forEach(c -> expected.append(c).append(' '));
        assertEquals(expected.toString(), output);
    }
}
