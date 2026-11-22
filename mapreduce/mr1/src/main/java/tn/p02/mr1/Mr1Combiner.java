package tn.p02.mr1;

import java.io.IOException;

import org.apache.hadoop.mapreduce.Reducer;

/** Combiner : fusionne les stats partielles (somme + effectif + max, jamais des moyennes). */
public class Mr1Combiner extends Reducer<AccountStepKey, StatsWritable, AccountStepKey, StatsWritable> {
    private final StatsWritable acc = new StatsWritable();

    @Override
    protected void reduce(AccountStepKey key, Iterable<StatsWritable> values, Context context)
            throws IOException, InterruptedException {
        acc.reset();
        for (StatsWritable v : values) acc.merge(v);
        context.write(key, acc);
    }
}
