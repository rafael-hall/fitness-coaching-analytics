{#- Epley formula: 1RM = load * (1 + reps / 30). It is only reasonable for
    low-to-moderate rep counts, so sets above 12 reps return null. -#}
{% macro estimated_one_rep_max(load_column, reps_column) -%}
    case
        when {{ load_column }} is not null and {{ reps_column }} between 1 and 12
            then round({{ load_column }} * (1 + {{ reps_column }} / 30.0), 2)
    end
{%- endmacro %}
