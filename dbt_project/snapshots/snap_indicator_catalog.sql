{% snapshot snap_indicator_catalog %}

{{
    config(
        target_schema='snapshots',
        unique_key='indicator_id',
        strategy='check',
        check_cols=['indicator_name', 'category', 'unit', 'frequency', 'description'],
        invalidate_hard_deletes=True
    )
}}

SELECT
    indicator_id,
    indicator_code,
    indicator_name,
    category,
    unit,
    frequency,
    source_system,
    description
FROM {{ ref('stg_indicator_catalog') }}

{% endsnapshot %}
