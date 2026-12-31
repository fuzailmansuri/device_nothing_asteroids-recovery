import argparse
import contextlib
import io
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

from check import check_fbe_api


HARNESS = r'''
#include <cassert>
#include <cstdlib>
#include <string>
#include <vector>
using std::string;
#define LOGINFO(...) static_cast<void>(0)
#define LOGERR(...) static_cast<void>(0)
#define TW_IS_FBE 1
bool is_fbe = true;
bool mount_ok = true;
bool decrypt_ok = true;
bool fstab_exists = true;
int decrypt_calls = 0;
int marked_users = 0;
int post_decrypt_calls = 0;
string crypto_type;
struct users_struct { string userId; bool isDecrypted; };
std::vector<users_struct> Users_List;
namespace DataManager { int GetIntValue(int) { return is_fbe; } }
namespace TWFunc { bool Path_Exists(const string&) { return fstab_exists; } }
namespace msg { constexpr int kError = 1; }
struct Msg {
    Msg(const char*) {}
    Msg(int, const char*) {}
    Msg& operator()(int) { return *this; }
};
void gui_msg(const Msg&) {}
void gui_err(const char*) {}
void property_set(const char*, const char*) {}
void usleep(int) {}
namespace android::keystore {
bool Decrypt_User(int, const string&) { ++decrypt_calls; return decrypt_ok; }
}
struct TWPartition {
    bool Mount_To_Decrypt = true;
    string Actual_Block_Device = "/dev/block/userdata";
    string Mount_Point = "/data";
    string Current_File_System = "f2fs";
    bool Mount(bool) { return true; }
    bool UnMount(bool) { return true; }
};
struct TWPartitionManager {
    std::vector<TWPartition*> Partitions;
    int Decrypt_Device(string Password, int user_id);
    void Set_Crypto_State() {}
    void Set_Crypto_Type(const string& value) { crypto_type = value; }
    bool Mount_By_Path(const char*, bool) { return mount_ok; }
    void Mark_User_Decrypted(int) { ++marked_users; }
    void Post_Decrypt(const char*) { ++post_decrypt_calls; }
};
namespace android::vold {
@METADATA_DECLARATION@;
bool fscrypt_mount_metadata_encrypted(
        const std::string& block_device, const std::string& mount_point,
        bool needs_encrypt, bool should_format, const std::string& fs_type,
        const std::string& zoned_device, std::string fstab_path) {
    assert(block_device == "/dev/block/userdata" && mount_point == "/data");
    assert(!needs_encrypt && !should_format && fs_type == "f2fs");
    assert(zoned_device.empty());
    assert(fstab_path == (fstab_exists ? "/etc/additional.fstab" : ""));
    return true;
}
}
@DECRYPT_FUNCTION@
int main() {
    TWPartition partition;
    TWPartition* Decrypt_Data = &partition;
    string additional_fstab = "/etc/additional.fstab";
    assert(@METADATA_CALL@);
    fstab_exists = false;
    assert(@METADATA_CALL@);
    fstab_exists = true;
    TWPartitionManager manager;
    manager.Partitions.push_back(&partition);
    Users_List = {{"10", false}};
#if defined(TW_INCLUDE_CRYPTO) && defined(TW_INCLUDE_FBE)
    assert(manager.Decrypt_Device("credential", 10) == 0);
    assert(decrypt_calls == 1 && marked_users == 1 && crypto_type == "file");
    decrypt_ok = false;
    assert(manager.Decrypt_Device("credential", 10) == -1);
    assert(decrypt_calls == 2 && marked_users == 1);
    Users_List[0].isDecrypted = true;
    assert(manager.Decrypt_Device("credential", 10) == 0 && decrypt_calls == 2);
    mount_ok = false;
    assert(manager.Decrypt_Device("credential", 10) == -1 && decrypt_calls == 2);
    mount_ok = true;
    Users_List = {{"0", false}};
    decrypt_ok = true;
    assert(manager.Decrypt_Device("credential", 0) == 0);
    assert(decrypt_calls == 3 && marked_users == 2 && post_decrypt_calls == 1);
#else
    assert(manager.Decrypt_Device("credential", 10) == -1 && decrypt_calls == 0);
#endif
    int calls_before = decrypt_calls;
    int marks_before = marked_users;
    int posts_before = post_decrypt_calls;
    is_fbe = false;
    assert(manager.Decrypt_Device("credential", 0) == -1);
    assert(decrypt_calls == calls_before && marked_users == marks_before);
    assert(post_decrypt_calls == posts_before);
}
'''


def expect_failure(fixture, expected):
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            check_fbe_api(fixture)
    except SystemExit as error:
        if expected not in str(error):
            raise SystemExit(f"Unexpected FBE compatibility diagnostic: {error}") from error
    else:
        raise SystemExit(f"FBE guard accepted regression: {expected}")


def test_fbe_compat(source_tree):
    check_fbe_api(source_tree)
    manager = (source_tree / "bootable/recovery/partitionmanager.cpp").read_text()
    function = re.search(r"int TWPartitionManager::Decrypt_Device\(.*?\n}", manager, re.DOTALL)
    call = re.search(r"(android::vold::fscrypt_mount_metadata_encrypted\(.*\))\)\s*{", manager)
    header = (source_tree / "system/vold/MetadataCrypt.h").read_text()
    declaration = re.search(r"bool fscrypt_mount_metadata_encrypted\(.*?\);", header, re.DOTALL)
    if not function or not call or not declaration:
        raise SystemExit("Unable to extract pinned recovery/vold functions for regression testing")
    harness = HARNESS.replace("@DECRYPT_FUNCTION@", function[0])
    harness = harness.replace("@METADATA_CALL@", call[1])
    harness = harness.replace("@METADATA_DECLARATION@", declaration[0].removesuffix(";"))
    with tempfile.TemporaryDirectory(prefix="twrp-fbe-compat-") as directory:
        fixture = Path(directory)
        for filename in ("bootable/recovery/partition.cpp", "bootable/recovery/partitionmanager.cpp",
                         "system/vold/MetadataCrypt.h"):
            destination = fixture / filename
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source_tree / filename, destination)
        destination = fixture / "bootable/recovery/partitionmanager.cpp"
        for retired in ("set_partition_data", "cryptfs_check_footer", "cryptfs_get_password_type",
                        "delete_crypto_blk_dev", "cryptfs_check_passwd"):
            destination.write_text(manager + f"\nvoid regression() {{ {retired}(); }}\n")
            expect_failure(fixture, retired)
        destination.write_text(manager.replace('Current_File_System, "",', 'Current_File_System,'))
        expect_failure(fixture, "metadata argument seven")
        destination.write_text(manager)
        metadata = fixture / "system/vold/MetadataCrypt.h"
        metadata.write_text(header.replace("zoned_device", "changed_parameter"))
        expect_failure(fixture, "metadata-mount parameters changed")
        metadata.write_text(header)
        source = fixture / "fbe_compat.cpp"
        source.write_text(harness)
        executable = fixture / "fbe_compat.exe"
        for defines in ((), ("TW_INCLUDE_CRYPTO",), ("TW_INCLUDE_CRYPTO", "TW_INCLUDE_FBE")):
            subprocess.run(["g++", "-std=c++17", "-Wall", "-Wextra", "-Werror",
                            "-Wno-unused-parameter", *(f"-D{define}" for define in defines),
                            str(source), "-o", str(executable)], check=True)
            subprocess.run([str(executable)], check=True)
    print("FBE source guards and host-compiled recovery control flow (three configurations): OK")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("source_tree", type=Path)
    arguments = parser.parse_args()
    test_fbe_compat(arguments.source_tree)


if __name__ == "__main__":
    main()
