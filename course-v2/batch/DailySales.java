import java.io.IOException;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.fs.Path;
import org.apache.hadoop.io.*;
import org.apache.hadoop.mapreduce.*;
import org.apache.hadoop.mapreduce.lib.input.FileInputFormat;
import org.apache.hadoop.mapreduce.lib.output.FileOutputFormat;

/** 输入为去重、已付款快照；金额使用整数分，业务日期由导出端计算。 */
public final class DailySales {
    public static class SalesMapper extends Mapper<LongWritable, Text, Text, Text> {
        protected void map(LongWritable key, Text value, Context context) throws IOException, InterruptedException {
            String[] fields = value.toString().split("\t", -1);
            if (fields.length != 6) throw new IOException("Invalid snapshot row");
            long quantity = Long.parseLong(fields[4]), cents = Long.parseLong(fields[5]);
            if (quantity <= 0 || cents < 0) throw new IOException("Invalid sales amount");
            context.write(new Text(fields[1]+"\t"+fields[2]+"\t"+fields[3]), new Text(quantity+"\t"+cents));
        }
    }
    public static class SalesReducer extends Reducer<Text, Text, Text, Text> {
        protected void reduce(Text key, Iterable<Text> values, Context context) throws IOException, InterruptedException {
            long quantity=0, cents=0;
            for (Text value : values) {
                String[] fields=value.toString().split("\t");
                quantity=Math.addExact(quantity,Long.parseLong(fields[0]));
                cents=Math.addExact(cents,Long.parseLong(fields[1]));
            }
            context.write(key,new Text(quantity+"\t"+cents));
        }
    }
    public static void main(String[] args) throws Exception {
        if (args.length != 2) throw new IllegalArgumentException("input output required");
        Job job=Job.getInstance(new Configuration(),"yueji-daily-sales");
        job.setJarByClass(DailySales.class);
        job.setMapperClass(SalesMapper.class); job.setReducerClass(SalesReducer.class);
        job.setMapOutputKeyClass(Text.class); job.setMapOutputValueClass(Text.class);
        job.setOutputKeyClass(Text.class); job.setOutputValueClass(Text.class);
        job.setNumReduceTasks(1);
        FileInputFormat.addInputPath(job,new Path(args[0]));
        FileOutputFormat.setOutputPath(job,new Path(args[1]));
        System.exit(job.waitForCompletion(true)?0:1);
    }
}
