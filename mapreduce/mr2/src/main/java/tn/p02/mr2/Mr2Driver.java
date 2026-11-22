package tn.p02.mr2;

import java.nio.charset.StandardCharsets;

import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.conf.Configured;
import org.apache.hadoop.fs.FSDataOutputStream;
import org.apache.hadoop.fs.FileSystem;
import org.apache.hadoop.fs.Path;
import org.apache.hadoop.io.NullWritable;
import org.apache.hadoop.io.Text;
import org.apache.hadoop.mapreduce.Counter;
import org.apache.hadoop.mapreduce.CounterGroup;
import org.apache.hadoop.mapreduce.Job;
import org.apache.hadoop.mapreduce.lib.input.FileInputFormat;
import org.apache.hadoop.mapreduce.lib.output.FileOutputFormat;
import org.apache.hadoop.mapreduce.lib.output.LazyOutputFormat;
import org.apache.hadoop.mapreduce.lib.output.MultipleOutputs;
import org.apache.hadoop.mapreduce.lib.output.TextOutputFormat;
import org.apache.hadoop.util.Tool;
import org.apache.hadoop.util.ToolRunner;

/**
 * MR2 - indicateurs historiques glissants (strictement passes) + vue batch gelee.
 *
 * hadoop jar p02-mr2.jar -D p02.as.of.step=500 -D p02.window=24 -D p02.view.version=v1 \
 *            -D mapreduce.job.reduces=2 <entree = sortie account_step de MR1> <sortie>
 * (les options -D se mettent AVANT les chemins)
 *
 * Sorties : <sortie>/features_history/  <sortie>/batch_view/  <sortie>/rejected/  <sortie>/quality/counters.txt
 */
public class Mr2Driver extends Configured implements Tool {

    @Override
    public int run(String[] args) throws Exception {
        if (args.length != 2) {
            System.err.println("Usage: hadoop jar p02-mr2.jar -D p02.as.of.step=N [-D p02.window=24] "
                    + "[-D p02.view.version=v1] [-D mapreduce.job.reduces=N] <entree> <sortie>");
            return 2;
        }
        Configuration conf = getConf();
        if (conf.getInt(Mr2Reducer.CONF_AS_OF, -1) < 1) {
            System.err.println("Parametre obligatoire manquant : -D p02.as.of.step=<dernier step de la periode d'historique>");
            return 2;
        }

        Job job = Job.getInstance(conf, "p02-mr2-rolling-features");
        job.setJarByClass(Mr2Driver.class);

        job.setMapperClass(Mr2Mapper.class);
        job.setPartitionerClass(EntityPartitioner.class);
        job.setGroupingComparatorClass(EntityGroupingComparator.class);
        job.setReducerClass(Mr2Reducer.class);

        job.setMapOutputKeyClass(EntityStepKey.class);
        job.setMapOutputValueClass(ProfileWritable.class);
        job.setOutputKeyClass(NullWritable.class);
        job.setOutputValueClass(Text.class);

        MultipleOutputs.addNamedOutput(job, Mr2Reducer.FEATURES_OUTPUT, TextOutputFormat.class, NullWritable.class, Text.class);
        MultipleOutputs.addNamedOutput(job, Mr2Reducer.BATCHVIEW_OUTPUT, TextOutputFormat.class, NullWritable.class, Text.class);
        MultipleOutputs.addNamedOutput(job, Mr2Mapper.REJECTED_OUTPUT, TextOutputFormat.class, NullWritable.class, Text.class);
        LazyOutputFormat.setOutputFormatClass(job, TextOutputFormat.class);

        Path out = new Path(args[1]);
        FileInputFormat.addInputPath(job, new Path(args[0]));
        FileOutputFormat.setOutputPath(job, out);

        boolean ok = job.waitForCompletion(true);
        if (ok) writeQuality(job, out);
        return ok ? 0 : 1;
    }

    /** Ecrit les compteurs de qualite dans <sortie>/quality/counters.txt (preuve versionnee). */
    private void writeQuality(Job job, Path out) throws Exception {
        StringBuilder sb = new StringBuilder();
        sb.append("as_of_step=").append(job.getConfiguration().get(Mr2Reducer.CONF_AS_OF)).append('\n');
        sb.append("window=").append(job.getConfiguration().getInt(Mr2Reducer.CONF_WINDOW, 24)).append('\n');
        sb.append("view_version=").append(job.getConfiguration().get(Mr2Reducer.CONF_VERSION, "v1")).append('\n');
        CounterGroup g = job.getCounters().getGroup(Mr2Mapper.QUALITY);
        for (Counter c : g) sb.append(c.getName()).append('=').append(c.getValue()).append('\n');
        FileSystem fs = out.getFileSystem(job.getConfiguration());
        try (FSDataOutputStream o = fs.create(new Path(out, "quality/counters.txt"), false)) {
            o.write(sb.toString().getBytes(StandardCharsets.UTF_8));
        }
    }

    public static void main(String[] args) throws Exception {
        System.exit(ToolRunner.run(new Configuration(), new Mr2Driver(), args));
    }
}
