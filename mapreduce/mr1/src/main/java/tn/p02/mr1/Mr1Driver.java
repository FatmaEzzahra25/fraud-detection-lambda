package tn.p02.mr1;

import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.conf.Configured;
import org.apache.hadoop.fs.Path;
import org.apache.hadoop.io.NullWritable;
import org.apache.hadoop.io.Text;
import org.apache.hadoop.mapreduce.Job;
import org.apache.hadoop.mapreduce.lib.input.FileInputFormat;
import org.apache.hadoop.mapreduce.lib.output.FileOutputFormat;
import org.apache.hadoop.mapreduce.lib.output.LazyOutputFormat;
import org.apache.hadoop.mapreduce.lib.output.MultipleOutputs;
import org.apache.hadoop.mapreduce.lib.output.TextOutputFormat;
import org.apache.hadoop.util.Tool;
import org.apache.hadoop.util.ToolRunner;

/**
 * MR1 - profils par compte emetteur et par step.
 *
 * hadoop jar p02-mr1.jar <entree> <sortie> [-D p02.min.step=1 -D p02.max.step=500
 *                                          -D mapreduce.job.reduces=2]
 *
 * Sorties : <sortie>/account_step/part-r-*  et  <sortie>/rejected/part-m-*
 * Hadoop refuse de demarrer si <sortie> existe deja : jamais d'ecrasement silencieux.
 */
public class Mr1Driver extends Configured implements Tool {

    @Override
    public int run(String[] args) throws Exception {
        if (args.length != 2) {
            System.err.println("Usage: hadoop jar p02-mr1.jar <entree> <sortie> "
                    + "[-D p02.min.step=N] [-D p02.max.step=N] [-D mapreduce.job.reduces=N]");
            return 2;
        }
        Job job = Job.getInstance(getConf(), "p02-mr1-account-step");
        job.setJarByClass(Mr1Driver.class);

        job.setMapperClass(Mr1Mapper.class);
        job.setCombinerClass(Mr1Combiner.class);
        job.setReducerClass(Mr1Reducer.class);

        job.setMapOutputKeyClass(AccountStepKey.class);
        job.setMapOutputValueClass(StatsWritable.class);
        job.setOutputKeyClass(NullWritable.class);
        job.setOutputValueClass(Text.class);

        MultipleOutputs.addNamedOutput(job, Mr1Reducer.ACCOUNT_STEP_OUTPUT,
                TextOutputFormat.class, NullWritable.class, Text.class);
        MultipleOutputs.addNamedOutput(job, Mr1Mapper.REJECTED_OUTPUT,
                TextOutputFormat.class, NullWritable.class, Text.class);
        LazyOutputFormat.setOutputFormatClass(job, TextOutputFormat.class);

        FileInputFormat.addInputPath(job, new Path(args[0]));
        FileOutputFormat.setOutputPath(job, new Path(args[1]));

        return job.waitForCompletion(true) ? 0 : 1;
    }

    public static void main(String[] args) throws Exception {
        System.exit(ToolRunner.run(new Configuration(), new Mr1Driver(), args));
    }
}
