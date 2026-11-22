package tn.p02.mr2;

import java.io.IOException;
import java.util.ArrayList;
import java.util.List;

import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.io.NullWritable;
import org.apache.hadoop.io.Text;
import org.apache.hadoop.mapreduce.Reducer;
import org.apache.hadoop.mapreduce.lib.output.MultipleOutputs;

/**
 * Reducer MR2 : un appel par entite, steps deja tries (tri secondaire).
 * Ecrit features_history/ (une ligne par (entite, step)) et batch_view/ (profil gele a as.of.step).
 */
public class Mr2Reducer extends Reducer<EntityStepKey, ProfileWritable, NullWritable, Text> {

    public static final String CONF_AS_OF = "p02.as.of.step";
    public static final String CONF_WINDOW = "p02.window";
    public static final String CONF_VERSION = "p02.view.version";
    public static final String FEATURES_OUTPUT = "features";
    public static final String BATCHVIEW_OUTPUT = "batchview";

    private MultipleOutputs<NullWritable, Text> mos;
    private int asOf;
    private int window;
    private String version;
    private final Text line = new Text();

    @Override
    protected void setup(Context context) {
        Configuration conf = context.getConfiguration();
        asOf = conf.getInt(CONF_AS_OF, -1);
        window = conf.getInt(CONF_WINDOW, 24);
        version = conf.get(CONF_VERSION, "v1");
        mos = new MultipleOutputs<NullWritable, Text>(context);
    }

    @Override
    protected void reduce(EntityStepKey key, Iterable<ProfileWritable> values, Context context)
            throws IOException, InterruptedException {
        String entity = key.getEntity();
        List<ProfileRow> entries = new ArrayList<ProfileRow>();
        for (ProfileWritable v : values) entries.add(v.toRow());   // copie : l'objet v est reutilise par Hadoop

        context.getCounter(Mr2Mapper.QUALITY, "ENTITIES").increment(1);

        for (String row : FeatureCalc.features(entity, entries, window)) {
            line.set(row);
            mos.write(FEATURES_OUTPUT, NullWritable.get(), line, "features_history/part");
            context.getCounter(Mr2Mapper.QUALITY, "FEATURE_ROWS").increment(1);
            if (row.endsWith(",0")) context.getCounter(Mr2Mapper.QUALITY, "FEATURE_ROWS_NO_HISTORY").increment(1);
        }

        for (ProfileRow r : entries) {
            if (r.step > asOf) context.getCounter(Mr2Mapper.QUALITY, "STEPS_AFTER_AS_OF").increment(1);
        }
        String snap = FeatureCalc.snapshot(entity, entries, asOf, window, version);
        if (snap != null) {
            line.set(snap);
            mos.write(BATCHVIEW_OUTPUT, NullWritable.get(), line, "batch_view/part");
            context.getCounter(Mr2Mapper.QUALITY, "SNAPSHOT_ROWS").increment(1);
        }
    }

    @Override
    protected void cleanup(Context context) throws IOException, InterruptedException {
        mos.close();
    }
}
