# Fitness Park – Gym Location Analysis in Madrid

## Project overview

This project aims to support Fitness Park's expansion decisions by identifying promising neighbourhoods in Madrid for opening a new gym.

The idea is to combine information about existing gyms, neighbourhood characteristics, demographics, income and public transport. We use this data to understand where gym chains currently operate, identify neighbourhoods with similar characteristics, and estimate whether opening a new Fitness Park could be financially attractive.

The project is a decision-support tool: it helps create and compare a shortlist of candidate neighbourhoods, but the final decision should also consider real-estate conditions and on-site visits.

## Main steps

1. **Collect the data** – Gather information about Madrid's neighbourhoods, existing gyms and relevant local indicators.
2. **Prepare the data** – Clean and standardise the datasets, check gym locations and connect gyms and indicators to the corresponding neighbourhoods.
3. **Explore the data** – Analyse the distributions and relationships between neighbourhood characteristics, gym locations and the competitive landscape.
4. **Build the models** – Use classification to study which neighbourhoods resemble those already selected by gym chains, and clustering to identify groups of similar neighbourhoods.
5. **Evaluate candidate locations** – Estimate potential demand, competition and cannibalisation, then assess the expected incremental financial contribution of a new gym.
6. **Interpret the results** – Compare candidate neighbourhoods and produce a shortlist to support Fitness Park's expansion decisions.

## Repository structure

### `original_files/`

Contains the original source files collected for the project.

### `data_processing/`

Contains the scripts and/or notebooks used to clean, transform and combine the source data into datasets suitable for analysis.

### `csv_files/`

Contains the CSV datasets produced or used during the project, including the structured data used in the analysis.

### `Barrios/`

Contains the municipal polygons.

### `EDA/`

Contains the exploratory data analysis. This is where the prepared data are inspected and visualised to understand the neighbourhoods, gym distribution and relationships between variables.
