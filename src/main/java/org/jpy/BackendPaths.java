/*
 * Copyright 2026 jpy-consortium
 *
 * Licensed under the Apache License, Version 2.0 (the "License");
 * you may not use this file except in compliance with the License.
 * You may obtain a copy of the License at
 *
 *     http://www.apache.org/licenses/LICENSE-2.0
 *
 * Unless required by applicable law or agreed to in writing, software
 * distributed under the License is distributed on an "AS IS" BASIS,
 * WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
 * See the License for the specific language governing permissions and
 * limitations under the License.
 */

package org.jpy;

import java.io.File;

/**
 * Finds this jar's own Python module in a jpy wheel that carries both backends.
 *
 * <p>Such a wheel puts small selector modules ({@code jpy.py}, {@code jdl.py}) at the top of
 * site-packages and the real modules under {@code _jpy_backends/jni/} (the C extension modules) and
 * {@code _jpy_backends/ffm/} (the pure-Python FFM jpy). {@code jpy.jpyLib} and {@code jpy.jdlLib}
 * come from Python ({@code python -m jpyutil}, or a caller's own introspection), which may name a
 * selector module or the other backend's module. The jar on the class path decides the backend, so
 * each {@code PyLib} maps such a path to its own backend's file. Without this, the JNI jar would call
 * {@code System.load} on a {@code .py} file and fail with {@code UnsatisfiedLinkError}.
 */
final class BackendPaths {

    static final String BACKENDS_DIR = "_jpy_backends";
    static final String JNI = "jni";
    static final String FFM = "ffm";

    /**
     * Returns the path of {@code module} in {@code backend}'s folder of a two-backend jpy install, or
     * {@code path} unchanged when {@code path} is not part of one.
     *
     * @param path    the configured module path, such as the value of {@code jpy.jpyLib}; may be null
     * @param backend {@link #JNI} or {@link #FFM}
     * @param module  the module name: {@code jpy} or {@code jdl}
     */
    static String resolve(String path, String backend, String module) {
        if (path == null) {
            return null;
        }
        File file = new File(path).getAbsoluteFile();
        File dir = file.getParentFile();
        if (dir == null) {
            return path;
        }
        File siteDir = dir;
        File parent = dir.getParentFile();
        if (parent != null && BACKENDS_DIR.equals(parent.getName())) {
            // A backend's own module: _jpy_backends/<backend>/<file>
            if (backend.equals(dir.getName())) {
                return path;
            }
            siteDir = parent.getParentFile();
            if (siteDir == null) {
                return path;
            }
        }
        File backendDir = new File(new File(siteDir, BACKENDS_DIR), backend);
        File[] candidates = backendDir.listFiles();
        if (candidates == null) {
            return path;
        }
        for (File candidate : candidates) {
            String name = candidate.getName();
            if (FFM.equals(backend) ? name.equals(module + ".py") : isExtensionModule(name, module)) {
                return candidate.getPath();
            }
        }
        return path;
    }

    // A compiled extension module, such as jpy.cpython-312-darwin.so or jpy.cp312-win_amd64.pyd.
    private static boolean isExtensionModule(String name, String module) {
        return name.startsWith(module + ".") && (name.endsWith(".so") || name.endsWith(".pyd"));
    }

    private BackendPaths() {
    }
}
