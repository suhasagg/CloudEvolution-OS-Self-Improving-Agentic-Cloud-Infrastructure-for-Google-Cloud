"""Beam pipeline for report ingestion; execute explicitly via DataflowRunner."""
import json
def run(argv=None):
    import apache_beam as beam
    from apache_beam.options.pipeline_options import PipelineOptions
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument("--input-topic",required=True)
    parser.add_argument("--output-table",required=True)
    args,remaining=parser.parse_known_args(argv)
    def parse(raw):
        try:
            if len(raw)>1000000:
                return
            from cloudevolution.graph import key,canonical
            data=json.loads(raw)
            if not isinstance(data,dict) or data.get("scope")!="recommendation_only" or not isinstance(data.get("holdout_passed"),bool):
                return
            yield {"experiment_id":key(data),"evaluator":str(data["evaluator"]),"holdout_passed":data["holdout_passed"],"payload":canonical(data)}
        except (ValueError,TypeError,KeyError):
            return
    with beam.Pipeline(options=PipelineOptions(remaining,streaming=True,save_main_session=True)) as p:
        (p | beam.io.ReadFromPubSub(topic=args.input_topic) | beam.FlatMap(parse)
           | beam.io.WriteToBigQuery(args.output_table,schema="experiment_id:STRING,evaluator:STRING,holdout_passed:BOOLEAN,payload:STRING",
             create_disposition=beam.io.BigQueryDisposition.CREATE_NEVER,write_disposition=beam.io.BigQueryDisposition.WRITE_APPEND))
if __name__=="__main__":
    run()
