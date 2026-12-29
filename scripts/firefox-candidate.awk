# Select only the effective APT candidate for the amd64 Firefox package.
# The package-specific pin controls the version priority; repository rows may
# still show the broad origin pin (including -1). Never accept a different
# version's Mozilla row, or a candidate offered by an additional archive.
function version_row(version, priority) {
    selected = ("v" version == "v" candidate)
    if (selected) {
        matches++
        if (priority != "1000") invalid = 1
    }
}
$1 == "Candidate:" {
    if (NF != 2 || ++headers != 1) invalid = 1
    candidate = $2
    next
}
$1 == "Version" && $2 == "table:" {
    table = 1
    next
}
!table { next }
$1 == "***" && NF == 3 && $3 ~ /^-?[0-9]+$/ {
    version_row($2, $3)
    next
}
NF == 2 && $2 ~ /^-?[0-9]+$/ {
    version_row($1, $2)
    next
}
selected && NF {
    if ($1 ~ /^-?[0-9]+$/ && NF == 5 && $2 == "https://packages.mozilla.org/apt" && $3 == "mozilla/main" && $4 == "amd64" && $5 == "Packages")
        mozilla++
    else if (!($1 ~ /^-?[0-9]+$/ && NF == 2 && $2 == "/var/lib/dpkg/status"))
        invalid = 1
}
END {
    if (invalid || headers != 1 || matches != 1 || !mozilla || candidate !~ /^[0-9][0-9A-Za-z.+:~-]*$/)
        exit 1
    print candidate
}
