-- Raw layer: what each source sent, with nothing corrected.
-- Everything is rebuilt from the saved files, so old copies are dropped first.

drop schema if exists checks, marts, staging, raw, reference cascade;
create schema reference;
create schema raw;
create schema staging;
create schema marts;
create schema checks;

-- Hand-made lists from data/reference/. The CSV files are the originals.
create table reference.item_map (
    item text primary key,
    label text not null,
    capmas_series text not null unique,
    exposure text not null,
    world_price text,
    cpi_group text,
    fao_series text,
    fao_product text
);
create table reference.cpi_groups (
    food_group text primary key,
    label text not null,
    capmas_series text not null unique
);
create table reference.corrections (
    dataset text not null,
    series text not null,  -- '*' means every series
    month text not null,
    action text not null,
    value text,
    reason text not null
);
create table reference.check_exceptions (
    check_name text not null,
    series text not null,
    month text not null,
    reason text not null,
    primary key (check_name, series, month)
);

create table raw.source_file (
    path text primary key,
    publisher text not null,
    url text not null,
    pulled_utc timestamptz not null,
    bytes bigint not null,
    sha256 text not null
);
-- No primary key: CAPMAS sends some rows twice, and the checks need to see them.
create table raw.capmas (
    source_table text not null,
    series text not null,
    month date not null,
    value double precision
);
create table raw.fao_price (
    series text not null,
    month date not null,
    price double precision not null,
    primary key (series, month)
);
create table raw.gold_egypt (
    day date primary key,
    egp_per_gram_21k double precision not null  -- middle of the buy and sell price
);
create table raw.official_rate (
    source text not null,
    month date not null,
    egp_per_usd double precision not null,
    primary key (source, month)
);
create table raw.world_price (
    commodity text not null,
    month date not null,
    price double precision,
    primary key (commodity, month)
);
