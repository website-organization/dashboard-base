from sqlalchemy import inspect, text

notification_function = """
CREATE OR REPLACE FUNCTION {schema}.dashboard_notify(event_schema text,event_table text,row_data jsonb) RETURNS void
LANGUAGE plpgsql SET search_path = {schema}, pg_temp AS $body$
DECLARE
  source_data jsonb;
  customer_key text;
  target_key integer;
  freelancer_key integer;
  audiences text[];
BEGIN
    source_data := row_data;
    customer_key := row_data->>'customer_id';
    target_key := (row_data->>'target_id')::integer;
    freelancer_key := (row_data->>'freelancer_id')::integer;
    IF event_table = 'users' THEN freelancer_key := (row_data->>'id')::integer; END IF;
    IF event_table = 'targets' THEN target_key := (row_data->>'id')::integer; END IF;
    IF event_table = 'customers' THEN customer_key := row_data->>'id'; END IF;
    IF event_table IN ('job_attempts','job_logs') THEN
      SELECT jsonb_build_object('payload',j.payload) INTO source_data FROM jobs j WHERE j.id = (row_data->>'job_id')::integer;
    END IF;
    IF source_data ? 'payload' THEN
      source_data := source_data->'payload';
      customer_key := coalesce(customer_key, source_data->>'customer_id');
      SELECT coalesce(customer_key, b.customer_id) INTO customer_key
        FROM (SELECT 1) seed LEFT JOIN website_builds b
        ON b.id = (CASE WHEN source_data->>'build_id' ~ '^[0-9]{1,10}$'
          THEN source_data->>'build_id' END)::bigint;
      SELECT coalesce(customer_key, u.customer_id) INTO customer_key
        FROM (SELECT 1) seed LEFT JOIN update_requests u
        ON u.id = (CASE WHEN source_data->>'update_request_id' ~ '^[0-9]{1,10}$'
          THEN source_data->>'update_request_id' END)::bigint;
      SELECT coalesce(customer_key, d.customer_id) INTO customer_key
        FROM (SELECT 1) seed LEFT JOIN domains d
        ON d.id = (CASE WHEN source_data->>'domain_id' ~ '^[0-9]{1,10}$'
          THEN source_data->>'domain_id' END)::bigint;
    END IF;
    IF customer_key IS NULL AND coalesce(source_data->>'invoice_id',row_data->>'invoice_id') IS NOT NULL THEN
      SELECT i.customer_id INTO customer_key FROM invoices i
        WHERE i.id = (CASE WHEN coalesce(source_data->>'invoice_id',row_data->>'invoice_id') ~ '^[0-9]{1,10}$'
          THEN coalesce(source_data->>'invoice_id',row_data->>'invoice_id') END)::bigint;
    END IF;
    IF customer_key IS NULL AND row_data ? 'request_id' THEN
      SELECT p.customer_id INTO customer_key FROM portal_requests p WHERE p.id = (row_data->>'request_id')::integer;
    END IF;
    IF customer_key IS NULL AND row_data ? 'slug' THEN
      SELECT c.id INTO customer_key FROM customers c WHERE c.slug = row_data->>'slug';
    END IF;
    IF customer_key IS NULL AND target_key IS NOT NULL THEN
      SELECT c.id INTO customer_key FROM customers c WHERE c.target_id = target_key;
    END IF;
    IF target_key IS NULL AND customer_key IS NOT NULL THEN
      SELECT c.target_id INTO target_key FROM customers c WHERE c.id = customer_key;
    END IF;
    IF freelancer_key IS NULL AND target_key IS NOT NULL THEN
      SELECT a.freelancer_id INTO freelancer_key FROM lead_assignments a WHERE a.target_id = target_key;
    END IF;
    audiences := ARRAY['admin'];
    IF event_table IN ('offer_settings','billing_settings','admin_preview_settings') THEN
      audiences := array_append(audiences,'everyone');
    END IF;
    IF customer_key IS NOT NULL THEN audiences := array_append(audiences,'customer:' || customer_key); END IF;
    IF freelancer_key IS NOT NULL THEN audiences := array_append(audiences,'freelancer:' || freelancer_key::text); END IF;
    PERFORM pg_notify('dashboard_changes',json_build_object(
      'schema',event_schema,'table',event_table,'audiences',audiences)::text);
  RETURN;
END;
$body$;
"""


def install_notifications(connection):
    schema = connection.scalar(text("SELECT current_schema()"))
    quoted = connection.dialect.identifier_preparer.quote(schema)
    connection.execute(text(notification_function.replace("{schema}", quoted)))
    for table in inspect(connection).get_table_names(schema=schema):
        if table in {"alembic_version", "audit_logs", "portal_login_limits"}:
            continue
        install_table_notifications(connection, schema, table)


def install_table_notifications(connection, schema, table):
    quote = connection.dialect.identifier_preparer.quote
    name = quote(schema) + "." + quote(table)
    fields = {column["name"] for column in inspect(connection).get_columns(table, schema=schema)}
    selected = fields & {"id", "customer_id", "target_id", "freelancer_id", "slug", "invoice_id", "request_id", "job_id"}

    def projection(alias):
        pairs = [f"'{field}',{alias}.{quote(field)}" for field in sorted(selected)]
        if "payload" in fields:
            keys = ("customer_id", "build_id", "update_request_id", "invoice_id", "domain_id")
            payload = ",".join(f"'{key}',{alias}.payload->'{key}'" for key in keys)
            pairs.append("'payload',jsonb_build_object(" + payload + ")")
        return "jsonb_build_object(" + ",".join(pairs) + ")"

    function = quote(schema) + "." + quote("dashboard_changed_" + table)
    notify = quote(schema) + ".dashboard_notify(TG_TABLE_SCHEMA,TG_TABLE_NAME,"
    statement = "CREATE OR REPLACE FUNCTION " + function + "() RETURNS trigger LANGUAGE plpgsql AS $body$ BEGIN "
    statement += "IF TG_OP <> 'INSERT' THEN PERFORM " + notify + projection("OLD") + "); END IF; "
    statement += "IF TG_OP <> 'DELETE' THEN PERFORM " + notify + projection("NEW") + "); END IF; RETURN NULL; END; $body$"
    connection.execute(text(statement))
    connection.execute(text("DROP TRIGGER IF EXISTS dashboard_changed ON " + name))
    connection.execute(
        text("CREATE TRIGGER dashboard_changed AFTER INSERT OR UPDATE OR DELETE ON " + name + " FOR EACH ROW EXECUTE FUNCTION " + function + "()")
    )


def remove_notifications(connection):
    schema = connection.scalar(text("SELECT current_schema()"))
    quote = connection.dialect.identifier_preparer.quote
    for table in inspect(connection).get_table_names(schema=schema):
        connection.execute(text("DROP FUNCTION IF EXISTS " + quote(schema) + "." + quote("dashboard_changed_" + table) + "() CASCADE"))
    connection.execute(text("DROP FUNCTION IF EXISTS " + quote(schema) + ".dashboard_notify(text,text,jsonb) CASCADE"))
