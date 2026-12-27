#!/bin/zsh
# Runs the two-backend jpy matrix on this Mac: Python-first (pyfirst.py) and Java-first (JavaFirst.java)
# against the venvs ffm/build/venvs/dual-3.12 and dual-3.11, with JDK 21 and 25.
# Build first: mvn package (JNI jar), python setup.py build_ext (C modules), ffm/build.sh,
# dual/package.py, then install each wheel into its venv.
# Usage: dual/experiment.sh
cd "$(dirname "$0")/.."
ROOT=$PWD
J21=$HOME/.sdkman/candidates/java/21.0.11-tem
J25=$HOME/.sdkman/candidates/java/25.0.3-tem
RUN=$ROOT/ffm/build/dual-run
rm -rf $RUN && mkdir -p $RUN
cp dual/pyfirst.py $RUN/
cd $RUN   # not the repository root or dual/, whose jpyutil.py would shadow the installed one

pyfirst() {  # label python java_home [env assignments] -- pyfirst.py args
    local label=$1 py=$2 jh=$3; shift 3
    local envs=()
    while [[ $1 != -- ]]; do envs+=($1); shift; done; shift
    printf '%-34s ' "$label"
    env JAVA_HOME=$jh $envs $py $RUN/pyfirst.py "$@" 2>&1 | grep -E "^(backend|ERROR|[A-Za-z]*Error)" | head -1
}

echo "== Python-first"
P312=$ROOT/ffm/build/venvs/dual-3.12/bin/python
P311=$ROOT/ffm/build/venvs/dual-3.11/bin/python
pyfirst "3.12 JDK25 auto"                 $P312 $J25 -- -
pyfirst "3.12 JDK21 auto"                 $P312 $J21 -- -
pyfirst "3.12 JDK25 backend='jni'"        $P312 $J25 -- jni
pyfirst "3.12 JDK25 JPY_BACKEND=jni"      $P312 $J25 JPY_BACKEND=jni -- -
pyfirst "3.12 JDK21 backend='ffm'"        $P312 $J21 -- ffm
pyfirst "3.12 JDK25 import jpy, then jni" $P312 $J25 -- jni import-first
pyfirst "3.12 JDK25 import jpy, then auto" $P312 $J25 -- - import-first
pyfirst "3.12 JDK25 backend='bogus'"      $P312 $J25 -- bogus
pyfirst "3.11 JDK25 auto"                 $P311 $J25 -- -
pyfirst "3.11 JDK25 backend='ffm'"        $P311 $J25 -- ffm

echo "== Java-first"
CJAR=$(ls $ROOT/target/jpy-*.jar | grep -v -e sources -e javadoc)
FJAR=$ROOT/ffm/build/dist/jpy-ffm-3.0.0.dev0.jar
SP=$ROOT/ffm/build/venvs/dual-3.12/lib/python3.12/site-packages
HOME312=$($P312 -c 'import sys; print(sys.base_prefix)')
javafirst() {  # label config-backend jar
    local label=$1 cfg=$2 jar=$3 dir=$RUN/cfg-$2
    if [[ ! -f $dir/jpyconfig.properties ]]; then
        mkdir -p $dir
        if [[ $cfg == auto ]]; then
            (cd $dir && JAVA_HOME=$J25 $P312 -m jpyutil -o $dir > /dev/null 2>&1)
        else
            (cd $dir && JAVA_HOME=$J25 $P312 -m jpyutil -o $dir --backend $cfg > /dev/null 2>&1)
        fi
    fi
    printf '%-34s config jpyLib %-34s ' "$label" "$(grep '^jpy.jpyLib' $dir/jpyconfig.properties | sed "s|.*site-packages/||")"
    PYTHONHOME=$HOME312 PYTHONPATH=$SP $J25/bin/java --enable-native-access=ALL-UNNAMED -cp $jar \
        -Djpy.config=$dir/jpyconfig.properties $ROOT/dual/JavaFirst.java 2>&1 \
        | grep -E '^python jpy|Exception|Error' | head -1 | sed "s|$SP/||g"
}
javafirst "JNI jar, config auto (JDK25)"    auto $CJAR
javafirst "JNI jar, config --backend jni"   jni  $CJAR
javafirst "FFM jar, config auto (JDK25)"  auto $FJAR
javafirst "FFM jar, config --backend jni" jni  $FJAR
