#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <map>
#include <regex>
#include <set>
#include <stdexcept>
#include <string>
#include <tuple>
#include <vector>

namespace {
constexpr const char* kVersion = "1.1.1";
const std::vector<std::string> kRequired = {
    "timestamp", "zone", "demand_kw", "renewable_kw", "price_per_kwh",
    "battery_capacity_kwh", "battery_initial_soc_kwh",
    "battery_max_charge_kw", "battery_max_discharge_kw"};

struct Interval {
    std::string timestamp, zone;
    double demand = 0.0, renewable = 0.0, price = 0.0, capacity = 0.0;
    double initial_soc = 0.0, max_charge = 0.0, max_discharge = 0.0;
};
struct Result {
    Interval input;
    double baseline_import = 0.0, grid_import = 0.0, grid_export = 0.0;
    double charge = 0.0, discharge = 0.0, soc = 0.0;
    double baseline_cost = 0.0, optimized_cost = 0.0;
};
struct Options {
    std::string input, output;
    double interval_hours = 1.0, charge_quantile = 0.35;
    double discharge_quantile = 0.65, peak_quantile = 0.75, efficiency = 0.95;
};

std::string trim(const std::string& value) {
    const auto first = value.find_first_not_of(" \t\r\n");
    if (first == std::string::npos) return "";
    const auto last = value.find_last_not_of(" \t\r\n");
    return value.substr(first, last - first + 1);
}

std::vector<std::string> parse_csv_line(const std::string& line) {
    std::vector<std::string> fields;
    std::string field;
    bool quoted = false, closed_quote = false;
    for (std::size_t i = 0; i < line.size(); ++i) {
        const char ch = line[i];
        if (quoted) {
            if (ch == '"') {
                if (i + 1 < line.size() && line[i + 1] == '"') {
                    field.push_back('"');
                    ++i;
                } else {
                    quoted = false;
                    closed_quote = true;
                }
            } else field.push_back(ch);
        } else if (ch == ',') {
            fields.push_back(field);
            field.clear();
            closed_quote = false;
        } else if (ch == '"' && field.empty() && !closed_quote) {
            quoted = true;
        } else {
            if (closed_quote && ch != ' ' && ch != '\t' && ch != '\r')
                throw std::runtime_error("unexpected character after a quoted CSV field");
            if (!closed_quote) field.push_back(ch);
        }
    }
    if (quoted) throw std::runtime_error("unterminated quoted CSV field");
    fields.push_back(field);
    return fields;
}

double parse_number(const std::string& raw, const std::string& field, std::size_t line) {
    const std::string value = trim(raw);
    if (value.empty())
        throw std::runtime_error("line " + std::to_string(line) + ": '" + field + "' is required");
    std::size_t consumed = 0;
    double parsed = 0.0;
    try { parsed = std::stod(value, &consumed); }
    catch (const std::exception&) {
        throw std::runtime_error("line " + std::to_string(line) + ": '" + field + "' must be a number");
    }
    if (consumed != value.size() || !std::isfinite(parsed))
        throw std::runtime_error("line " + std::to_string(line) + ": '" + field + "' must be finite numeric data");
    if (parsed < 0.0)
        throw std::runtime_error("line " + std::to_string(line) + ": '" + field + "' cannot be negative");
    return parsed;
}

std::int64_t days_from_civil(int year, unsigned month, unsigned day) {
    year -= month <= 2U ? 1 : 0;
    const int era = (year >= 0 ? year : year - 399) / 400;
    const unsigned year_of_era = static_cast<unsigned>(year - era * 400);
    const unsigned shifted_month = month > 2U ? month - 3U : month + 9U;
    const unsigned day_of_year = (153U * shifted_month + 2U) / 5U + day - 1U;
    const unsigned day_of_era = year_of_era * 365U + year_of_era / 4U
        - year_of_era / 100U + day_of_year;
    return static_cast<std::int64_t>(era) * 146097LL
        + static_cast<std::int64_t>(day_of_era) - 719468LL;
}

bool validate_timestamp(const std::string& value, std::size_t line,
                        int& offset_minutes, std::string& instant_key) {
    static const std::regex pattern(
        R"(^([0-9]{4})-([0-9]{2})-([0-9]{2})T([0-9]{2}):([0-9]{2})(:([0-9]{2})(\.([0-9]+))?)?(Z|([+-])([0-9]{2}):([0-9]{2}))?$)");
    std::smatch match;
    if (!std::regex_match(value, match, pattern))
        throw std::runtime_error("line " + std::to_string(line) + ": timestamp must use ISO 8601 date-time format with a T separator");
    const int year = std::stoi(match[1].str()), month = std::stoi(match[2].str());
    const int day = std::stoi(match[3].str()), hour = std::stoi(match[4].str());
    const int minute = std::stoi(match[5].str());
    const int second = match[7].matched ? std::stoi(match[7].str()) : 0;
    if (year < 1 || month < 1 || month > 12 || hour > 23 || minute > 59 || second > 59)
        throw std::runtime_error("line " + std::to_string(line) + ": timestamp contains an out-of-range date or time component");
    static const int month_days[] = {31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31};
    const bool leap = (year % 4 == 0 && year % 100 != 0) || year % 400 == 0;
    const int maximum_day = month_days[month - 1] + ((month == 2 && leap) ? 1 : 0);
    if (day < 1 || day > maximum_day)
        throw std::runtime_error("line " + std::to_string(line) + ": timestamp contains an invalid calendar date");
    offset_minutes = 0;
    if (match[10].matched && match[10].str() != "Z") {
        const int offset_hour = std::stoi(match[12].str()), offset_minute = std::stoi(match[13].str());
        if (offset_hour > 23 || offset_minute > 59)
            throw std::runtime_error("line " + std::to_string(line) + ": timestamp timezone offset is invalid");
        offset_minutes = offset_hour * 60 + offset_minute;
        if (match[11].str() == "-") offset_minutes = -offset_minutes;
    }

    const auto days = days_from_civil(year, static_cast<unsigned>(month),
                                      static_cast<unsigned>(day));
    const std::int64_t seconds = days * 86400LL + hour * 3600LL
        + minute * 60LL + second - static_cast<std::int64_t>(offset_minutes) * 60LL;
    std::string fraction = match[9].str();
    while (!fraction.empty() && fraction.back() == '0') fraction.pop_back();
    instant_key = std::to_string(seconds);
    if (!fraction.empty()) instant_key += "." + fraction;
    return match[10].matched;
}

std::vector<Interval> load_csv(const std::string& path) {
    std::ifstream input(path);
    if (!input) throw std::runtime_error("cannot read input '" + path + "'");
    std::string line;
    if (!std::getline(input, line)) throw std::runtime_error("input CSV is empty or has no header");
    if (line.compare(0, 3, "\xEF\xBB\xBF") == 0) line.erase(0, 3);
    const auto headers = parse_csv_line(line);
    std::map<std::string, std::size_t> index;
    for (std::size_t i = 0; i < headers.size(); ++i) {
        const std::string key = trim(headers[i]);
        if (index.count(key)) throw std::runtime_error("input CSV contains duplicate column names");
        index[key] = i;
    }
    for (const auto& name : kRequired)
        if (!index.count(name)) throw std::runtime_error("missing required column: " + name);

    std::vector<Interval> rows;
    std::map<std::string, std::tuple<double, double, double, double>> configs;
    std::map<std::string, std::set<std::string>> seen;
    std::map<std::string, std::set<std::string>> seen_instants;
    bool timezone_initialized = false, timezone_aware = false;
    int timezone_offset = 0;
    std::size_t line_number = 1;
    while (std::getline(input, line)) {
        ++line_number;
        if (trim(line).empty()) continue;
        const auto values = parse_csv_line(line);
        if (values.size() != headers.size())
            throw std::runtime_error("line " + std::to_string(line_number) + ": CSV field count does not match the header");
        auto get = [&](const std::string& name) -> const std::string& { return values[index.at(name)]; };
        Interval row;
        row.timestamp = trim(get("timestamp"));
        row.zone = trim(get("zone"));
        if (row.timestamp.empty()) throw std::runtime_error("line " + std::to_string(line_number) + ": 'timestamp' is required");
        if (row.zone.empty()) throw std::runtime_error("line " + std::to_string(line_number) + ": 'zone' is required");
        int row_offset = 0;
        std::string instant_key;
        const bool row_aware = validate_timestamp(
            row.timestamp, line_number, row_offset, instant_key
        );
        if (!timezone_initialized) {
            timezone_initialized = true;
            timezone_aware = row_aware;
            timezone_offset = row_offset;
        } else if (timezone_aware != row_aware || timezone_offset != row_offset) {
            throw std::runtime_error("timestamps must use one consistent timezone offset; use UTC timestamps ending in Z where possible");
        }
        row.demand = parse_number(get("demand_kw"), "demand_kw", line_number);
        row.renewable = parse_number(get("renewable_kw"), "renewable_kw", line_number);
        row.price = parse_number(get("price_per_kwh"), "price_per_kwh", line_number);
        row.capacity = parse_number(get("battery_capacity_kwh"), "battery_capacity_kwh", line_number);
        row.initial_soc = parse_number(get("battery_initial_soc_kwh"), "battery_initial_soc_kwh", line_number);
        row.max_charge = parse_number(get("battery_max_charge_kw"), "battery_max_charge_kw", line_number);
        row.max_discharge = parse_number(get("battery_max_discharge_kw"), "battery_max_discharge_kw", line_number);
        if (row.initial_soc > row.capacity)
            throw std::runtime_error("line " + std::to_string(line_number) + ": initial state of charge exceeds battery capacity");
        const auto config = std::make_tuple(row.capacity, row.initial_soc, row.max_charge, row.max_discharge);
        auto it = configs.find(row.zone);
        if (it == configs.end()) configs.emplace(row.zone, config);
        else {
            const auto& old = it->second;
            if (std::abs(std::get<0>(old) - row.capacity) > 1e-9 ||
                std::abs(std::get<1>(old) - row.initial_soc) > 1e-9 ||
                std::abs(std::get<2>(old) - row.max_charge) > 1e-9 ||
                std::abs(std::get<3>(old) - row.max_discharge) > 1e-9)
                throw std::runtime_error("line " + std::to_string(line_number) + ": battery configuration for zone '" + row.zone + "' changes");
        }
        if (!seen[row.zone].insert(row.timestamp).second)
            throw std::runtime_error("line " + std::to_string(line_number) + ": duplicate timestamp for zone '" + row.zone + "'");
        if (!seen_instants[row.zone].insert(instant_key).second)
            throw std::runtime_error("line " + std::to_string(line_number) + ": duplicate timestamp instant for zone '" + row.zone + "'");
        rows.push_back(row);
    }
    if (!input.eof()) throw std::runtime_error("error while reading input CSV");
    if (rows.empty()) throw std::runtime_error("input CSV contains no data rows");
    const auto& expected = seen.begin()->second;
    for (const auto& item : seen)
        if (item.second != expected)
            throw std::runtime_error("zone '" + item.first + "' does not contain the same timestamps as the other zones; city metrics require aligned intervals");
    return rows;
}

double finite_value(double value, const std::string& label) {
    if (!std::isfinite(value))
        throw std::runtime_error(label + " exceeds the finite numeric range");
    return value;
}

double finite_sum(double total, double value, const std::string& label) {
    return finite_value(total + value, label);
}

double quantile(std::vector<double> values, double q) {
    std::sort(values.begin(), values.end());
    if (values.empty()) return 0.0;
    const double position = static_cast<double>(values.size() - 1) * q;
    const auto lo = static_cast<std::size_t>(std::floor(position));
    const auto hi = static_cast<std::size_t>(std::ceil(position));
    if (lo == hi) return values[lo];
    const double fraction = position - static_cast<double>(lo);
    return values[lo] * (1.0 - fraction) + values[hi] * fraction;
}

void validate_options(const Options& o) {
    if (o.input.empty() || o.output.empty()) throw std::runtime_error("both --input and --output are required");
    if (!std::isfinite(o.interval_hours) || o.interval_hours <= 0.0)
        throw std::runtime_error("interval-hours must be finite and positive");
    if (!(0.0 <= o.charge_quantile && o.charge_quantile <= 1.0) ||
        !(0.0 <= o.discharge_quantile && o.discharge_quantile <= 1.0) ||
        !(0.0 <= o.peak_quantile && o.peak_quantile <= 1.0))
        throw std::runtime_error("quantiles must be between 0 and 1");
    if (o.charge_quantile >= o.discharge_quantile)
        throw std::runtime_error("charge-quantile must be lower than discharge-quantile");
    if (!std::isfinite(o.efficiency) || o.efficiency <= 0.0 || o.efficiency > 1.0)
        throw std::runtime_error("efficiency must be greater than 0 and at most 1");
    std::error_code error;
    const auto in = std::filesystem::weakly_canonical(o.input, error);
    if (error) throw std::runtime_error("cannot resolve input path: " + error.message());
    error.clear();
    const auto out = std::filesystem::weakly_canonical(o.output, error);
    if (error) throw std::runtime_error("cannot resolve output path: " + error.message());
    if (in == out) throw std::runtime_error("output must not overwrite input");
}

Options parse_args(int argc, char** argv) {
    Options o;
    for (int i = 1; i < argc; ++i) {
        const std::string arg = argv[i];
        if (arg == "--help" || arg == "-h") {
            std::cout << "CEDON " << kVersion << "\nUsage: cedon_cpp --input FILE --output FILE [options]\n"
                      << "  --interval-hours N       Duration represented by each row (default 1)\n"
                      << "  --charge-quantile N      Low-price threshold (default 0.35)\n"
                      << "  --discharge-quantile N   High-price threshold (default 0.65)\n"
                      << "  --peak-quantile N        Peak-load threshold (default 0.75)\n"
                      << "  --efficiency N           One-way battery efficiency (default 0.95)\n";
            std::exit(0);
        }
        if (arg == "--version") { std::cout << "CEDON " << kVersion << "\n"; std::exit(0); }
        if (i + 1 >= argc) throw std::runtime_error("missing value for option " + arg);
        const std::string value = argv[++i];
        auto number = [&](double& target) {
            std::size_t consumed = 0;
            try { target = std::stod(value, &consumed); }
            catch (const std::exception&) { throw std::runtime_error("invalid numeric value for " + arg); }
            if (consumed != value.size() || !std::isfinite(target))
                throw std::runtime_error("invalid numeric value for " + arg);
        };
        if (arg == "--input") o.input = value;
        else if (arg == "--output") o.output = value;
        else if (arg == "--interval-hours") number(o.interval_hours);
        else if (arg == "--charge-quantile") number(o.charge_quantile);
        else if (arg == "--discharge-quantile") number(o.discharge_quantile);
        else if (arg == "--peak-quantile") number(o.peak_quantile);
        else if (arg == "--efficiency") number(o.efficiency);
        else throw std::runtime_error("unknown option: " + arg);
    }
    validate_options(o);
    return o;
}

std::vector<Result> optimize(const std::vector<Interval>& rows, const Options& o,
                             std::map<std::string, double>& summary) {
    std::map<std::string, std::vector<Interval>> zones;
    std::map<std::string, std::map<std::string, Interval>> rows_by_timestamp;
    std::map<std::string, double> city_base, city_opt;
    for (const auto& row : rows) {
        zones[row.zone].push_back(row);
        rows_by_timestamp[row.timestamp][row.zone] = row;
        city_base[row.timestamp] = finite_sum(
            city_base[row.timestamp], std::max(0.0, row.demand - row.renewable),
            "city baseline grid demand"
        );
    }

    double baseline_peak = 0.0;
    for (const auto& item : city_base) baseline_peak = std::max(baseline_peak, item.second);
    double base_cost = 0.0, opt_cost = 0.0, base_energy = 0.0, opt_energy = 0.0;
    double renewable_energy = 0.0, charge_energy = 0.0, discharge_energy = 0.0;
    double total_battery_capacity = 0.0, initial_battery_soc = 0.0;
    const double energy_factor = finite_value(
        o.interval_hours * o.efficiency, "interval energy conversion factor"
    );
    if (energy_factor <= 0.0)
        throw std::runtime_error("interval-hours is too small for the selected efficiency");
    std::map<std::string, double> low_price, high_price, peak_load, state;
    std::vector<Result> results;

    for (auto& item : zones) {
        auto& zone_rows = item.second;
        std::sort(zone_rows.begin(), zone_rows.end(),
                  [](const Interval& a, const Interval& b) { return a.timestamp < b.timestamp; });
        std::vector<double> prices, loads;
        for (const auto& row : zone_rows) {
            prices.push_back(row.price);
            loads.push_back(std::max(0.0, row.demand - row.renewable));
        }
        low_price[item.first] = quantile(prices, o.charge_quantile);
        high_price[item.first] = quantile(prices, o.discharge_quantile);
        peak_load[item.first] = quantile(loads, o.peak_quantile);
        state[item.first] = zone_rows.front().initial_soc;
        total_battery_capacity = finite_sum(
            total_battery_capacity, zone_rows.front().capacity,
            "total battery energy capacity"
        );
        initial_battery_soc = finite_sum(
            initial_battery_soc, zone_rows.front().initial_soc,
            "total initial battery state of charge"
        );
    }

    struct Action {
        Interval input;
        double charge = 0.0;
        double discharge = 0.0;
        double state_after_action = 0.0;
        double grid_charge_request = 0.0;
    };

    // Allocate city-wide off-peak charging headroom pro rata across all zones.
    // This makes the dispatch independent of zone naming and map iteration order.
    for (const auto& time_entry : city_base) {
        const std::string& timestamp = time_entry.first;
        std::map<std::string, Action> actions;
        double total_grid_charge_request = 0.0;

        for (const auto& zone_entry : zones) {
            const std::string& zone = zone_entry.first;
            const Interval& row = rows_by_timestamp.at(timestamp).at(zone);
            const double net = std::max(0.0, row.demand - row.renewable);
            const double surplus = std::max(0.0, row.renewable - row.demand);
            const double current_state = state[zone];
            double charge = std::min({surplus, row.max_charge,
                std::max(0.0, row.capacity - current_state) / energy_factor});
            double state_after_action = finite_value(
                current_state + charge * energy_factor, "battery state of charge"
            );
            double discharge = 0.0;
            double grid_charge_request = 0.0;
            const bool low_signal = row.price <= low_price[zone] + 1e-12;
            const bool high_signal = row.price >= high_price[zone] - 1e-12;
            const bool peak_signal = net > 0.0 && net >= peak_load[zone] - 1e-12;

            if (charge <= 1e-12 && ((high_signal && !low_signal) || peak_signal)) {
                discharge = std::min({row.max_discharge, net,
                    finite_value(current_state * o.efficiency / o.interval_hours,
                                 "available battery discharge power")});
                state_after_action = finite_value(
                    current_state - discharge * o.interval_hours / o.efficiency,
                    "battery state of charge"
                );
            } else if (charge <= 1e-12 && low_signal && !high_signal) {
                grid_charge_request = std::min(row.max_charge,
                    std::max(0.0, row.capacity - current_state) / energy_factor);
                total_grid_charge_request += grid_charge_request;
            }
            actions.emplace(zone, Action{row, charge, discharge,
                                         state_after_action, grid_charge_request});
        }

        const double city_headroom = std::max(0.0, baseline_peak - time_entry.second);
        const double allocation_ratio = total_grid_charge_request > 0.0
            ? std::min(1.0, city_headroom / total_grid_charge_request) : 0.0;

        for (auto& action_entry : actions) {
            const std::string& zone = action_entry.first;
            Action& action = action_entry.second;
            const Interval& row = action.input;
            const double grid_charge = action.grid_charge_request * allocation_ratio;
            action.charge += grid_charge;
            double final_state = finite_value(
                action.state_after_action + grid_charge * energy_factor,
                "battery state of charge"
            );
            final_state = std::min(row.capacity, std::max(0.0, final_state));
            state[zone] = final_state;

            const double net = std::max(0.0, row.demand - row.renewable);
            const double grid_import = finite_value(std::max(0.0,
                row.demand + action.charge - row.renewable - action.discharge), "grid import");
            const double grid_export = finite_value(std::max(0.0,
                row.renewable - row.demand - action.charge), "grid export");
            const double row_base_cost = finite_value(
                net * o.interval_hours * row.price, "baseline cost"
            );
            const double row_opt_cost = finite_value(
                grid_import * o.interval_hours * row.price, "optimized cost"
            );
            const double baseline_interval_energy = finite_value(
                net * o.interval_hours, "baseline grid energy"
            );
            const double optimized_interval_energy = finite_value(
                grid_import * o.interval_hours, "optimized grid energy"
            );
            const double renewable_interval_energy = finite_value(
                row.renewable * o.interval_hours, "renewable generation energy"
            );
            const double charge_interval_energy = finite_value(
                action.charge * o.interval_hours, "battery charge energy"
            );
            const double discharge_interval_energy = finite_value(
                action.discharge * o.interval_hours, "battery discharge energy"
            );
            results.push_back({row, net, grid_import, grid_export, action.charge,
                               action.discharge, final_state, row_base_cost, row_opt_cost});
            base_cost = finite_sum(base_cost, row_base_cost, "baseline cost total");
            opt_cost = finite_sum(opt_cost, row_opt_cost, "optimized cost total");
            base_energy = finite_sum(base_energy, baseline_interval_energy, "baseline grid energy total");
            opt_energy = finite_sum(opt_energy, optimized_interval_energy, "optimized grid energy total");
            renewable_energy = finite_sum(renewable_energy, renewable_interval_energy, "renewable generation total");
            charge_energy = finite_sum(charge_energy, charge_interval_energy, "battery charge energy total");
            discharge_energy = finite_sum(discharge_energy, discharge_interval_energy, "battery discharge energy total");
            city_opt[timestamp] = finite_sum(city_opt[timestamp], grid_import, "city optimized grid demand");
        }
    }

    std::sort(results.begin(), results.end(), [](const Result& a, const Result& b) {
        return std::tie(a.input.timestamp, a.input.zone) < std::tie(b.input.timestamp, b.input.zone);
    });
    double optimized_peak = 0.0, final_battery_soc = 0.0;
    for (const auto& item : city_opt) optimized_peak = std::max(optimized_peak, item.second);
    for (const auto& item : state)
        final_battery_soc = finite_sum(
            final_battery_soc, item.second, "total final battery state of charge"
        );
    const double equivalent_full_cycles = total_battery_capacity > 0.0
        ? finite_value(discharge_energy / total_battery_capacity, "equivalent full cycles")
        : 0.0;
    const double cost_savings = base_cost - opt_cost;
    const double cost_savings_percent = finite_value(
        base_cost > 0.0 ? cost_savings / base_cost * 100.0 : 0.0,
        "cost savings percentage"
    );

    summary = {
        {"intervals", static_cast<double>(results.size())},
        {"zones", static_cast<double>(zones.size())},
        {"interval_hours", o.interval_hours},
        {"baseline_grid_energy_kwh", base_energy},
        {"optimized_grid_energy_kwh", opt_energy},
        {"renewable_generation_kwh", renewable_energy},
        {"battery_charge_input_kwh", charge_energy},
        {"battery_discharge_output_kwh", discharge_energy},
        {"baseline_cost", base_cost},
        {"optimized_cost", opt_cost},
        {"cost_savings", cost_savings},
        {"cost_savings_percent", cost_savings_percent},
        {"baseline_peak_grid_kw", baseline_peak},
        {"optimized_peak_grid_kw", optimized_peak},
        {"battery_energy_capacity_kwh", total_battery_capacity},
        {"initial_battery_state_of_charge_kwh", initial_battery_soc},
        {"final_battery_state_of_charge_kwh", final_battery_soc},
        {"equivalent_full_cycles", equivalent_full_cycles}
    };
    return results;
}

std::string csv_escape(const std::string& value) {
    if (value.find_first_of(",\"\r\n") == std::string::npos) return value;
    std::string escaped = "\"";
    for (char ch : value) {
        if (ch == '"') escaped += "\"\"";
        else escaped += ch;
    }
    escaped += '"';
    return escaped;
}

void write_output(const std::string& path, const std::vector<Result>& results) {
    const std::filesystem::path destination(path);
    if (!destination.parent_path().empty()) std::filesystem::create_directories(destination.parent_path());
    std::ofstream out(path, std::ios::trunc);
    if (!out) throw std::runtime_error("cannot write output '" + path + "'");
    out << "timestamp,zone,demand_kw,renewable_kw,price_per_kwh,battery_capacity_kwh,battery_initial_soc_kwh,battery_max_charge_kw,battery_max_discharge_kw,"
        << "baseline_grid_import_kw,grid_import_kw,grid_export_kw,battery_charge_kw,battery_discharge_kw,state_of_charge_kwh,baseline_cost,optimized_cost\n";
    out << std::setprecision(12);
    for (const auto& r : results) {
        const auto& x = r.input;
        out << csv_escape(x.timestamp) << ',' << csv_escape(x.zone) << ','
            << x.demand << ',' << x.renewable << ',' << x.price << ',' << x.capacity << ','
            << x.initial_soc << ',' << x.max_charge << ',' << x.max_discharge << ','
            << r.baseline_import << ',' << r.grid_import << ',' << r.grid_export << ','
            << r.charge << ',' << r.discharge << ',' << r.soc << ','
            << r.baseline_cost << ',' << r.optimized_cost << '\n';
    }
    if (!out) throw std::runtime_error("failed while writing output '" + path + "'");
}

void print_summary(const std::map<std::string, double>& summary) {
    std::cout << std::setprecision(12) << "{\n";
    std::size_t index = 0;
    for (const auto& item : summary) {
        std::cout << "  \"" << item.first << "\": " << item.second;
        if (++index != summary.size()) std::cout << ',';
        std::cout << '\n';
    }
    std::cout << "}\n";
}
} // namespace

int main(int argc, char** argv) {
    try {
        const Options options = parse_args(argc, argv);
        const auto rows = load_csv(options.input);
        std::map<std::string, double> summary;
        const auto results = optimize(rows, options, summary);
        write_output(options.output, results);
        print_summary(summary);
        return 0;
    } catch (const std::exception& error) {
        std::cerr << "cedon_cpp: error: " << error.what() << '\n';
        return 2;
    }
}
