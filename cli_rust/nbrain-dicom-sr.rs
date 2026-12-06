// Native Rust CLI for nbrain-dicom-sr-ihe-air (DICOM PS3.5 UID & IHE AIR verifier)
use std::env;

fn validate_dicom_uid(uid: &str) -> Result<(), &'static str> {
    if uid.is_empty() || uid.len() > 64 {
        return Err("UID must be 1..=64 characters");
    }
    let parts: Vec<&str> = uid.split('.').collect();
    if parts.len() < 2 {
        return Err("UID must contain at least two dot-separated components");
    }
    for comp in parts {
        if comp.is_empty() || !comp.bytes().all(|b| b.is_ascii_digit()) {
            return Err("UID components must be non-empty ASCII digits");
        }
        if comp.len() > 1 && comp.starts_with('0') {
            return Err("UID component has illegal leading zero per DICOM PS3.5");
        }
    }
    Ok(())
}

fn main() {
    let args: Vec<String> = env::args().collect();
    if args.len() > 1 && (args[1] == "--version" || args[1] == "-v") {
        println!("nbrain-dicom-sr 1.0.0 (Rust native x64)");
        return;
    }
    if args.len() > 1 && args[1] == "--self-test" {
        assert!(validate_dicom_uid("1.2.840.10008.5.1.4.1.1.88.33").is_ok());
        assert!(validate_dicom_uid("1.2.840.01.99").is_err());
        println!("{{\"self_test\":\"ok\",\"sop_class\":\"1.2.840.10008.5.1.4.1.1.88.33\",\"ihe_air_flag\":\"UNVERIFIED\"}}");
        return;
    }
    let target = if args.len() > 1 { &args[1] } else { "1.2.840.10008.5.1.4.1.1.88.33" };
    match validate_dicom_uid(target) {
        Ok(()) => println!("{{\"uid\":\"{}\",\"valid\":true}}", target),
        Err(msg) => {
            eprintln!("{{\"uid\":\"{}\",\"valid\":false,\"error\":\"{}\"}}", target, msg);
            std::process::exit(1);
        }
    }
}
