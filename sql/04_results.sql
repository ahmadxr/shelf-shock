-- Model results. A rebuild of the other layers does not touch this schema.

create schema if not exists results;

create table if not exists results.model_run (
    run_id text primary key,  -- made from the code version, the loaded files and the seed
    run_at timestamptz not null default now(),
    code_version text not null,
    data_version text not null,
    seed int not null,
    crisis_noise double precision not null,  -- times as noisy as calm months
    noise_link double precision not null,
    verdict text not null,
    details jsonb not null
);

create table if not exists results.fct_model_result (
    run_id text not null references results.model_run on delete cascade,
    outcome text not null,
    street_version text not null,  -- raw gold, corrected gold, or none when the street dollar is left out
    check_name text not null,      -- 'main' is the main model
    effect text not null,
    estimate double precision,     -- null when the rules hide it
    std_error double precision,
    widening_factor double precision,  -- range = estimate +/- factor x standard error
    low double precision,
    high double precision,
    months int not null,
    primary key (run_id, outcome, street_version, check_name, effect)
);

-- Answers of the what-if tool for the newest run. shelfshock.export writes it again each time.
create table if not exists results.fct_scenario (
    run_id text not null references results.model_run on delete cascade,
    food text not null,
    dollar text not null,          -- which dollar goes up
    dollar_rise double precision not null,  -- share: 0.2 is 20%
    price_rise double precision,   -- null when the range of the effect includes zero
    low double precision,
    high double precision,
    primary key (run_id, food, dollar, dollar_rise)
);
