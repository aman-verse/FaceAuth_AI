#ifndef _WIN32_WINNT
#define _WIN32_WINNT 0x0A00
#endif
#include <windows.h>
#include <setupapi.h>
#include <wtsapi32.h>
#include <stdio.h>

// Device Manager Camera and Image setup classes.
static const GUID classes[] = {
    {0xca3e7ab9,0xb4c3,0x4ae6,{0x82,0x51,0x57,0x9e,0xf9,0x33,0x89,0x0f}},
    {0x6bdd1fc6,0x810f,0x11d0,{0xbe,0xc7,0x08,0x00,0x2b,0xe2,0x09,0x2f}}
};
// DEVPKEY_Device_LastArrivalDate from devpkey.h
static const DEVPROPKEY arrival = {
    {0x83da6326,0x97a6,0x4088,{0x94,0x53,0xa1,0x92,0x3f,0x57,0x3b,0x29}},102
};

int main(int argc, char **argv) {
    LPSTR data = NULL;
    DWORD size = 0;
    LONGLONG login = 0;
    if (WTSQuerySessionInformationA(WTS_CURRENT_SERVER_HANDLE,WTS_CURRENT_SESSION,
                                   WTSSessionInfo,&data,&size)) {
        if (size >= sizeof(WTSINFOA)) login = ((WTSINFOA*)data)->LogonTime.QuadPart;
        WTSFreeMemory(data);
    }
    puts("FaceAuth camera timing check | No video capture");
    int count = 0, measured = 0;
    for (int c=0; c<2; c++) {
        HDEVINFO list = SetupDiGetClassDevsA(&classes[c],NULL,NULL,DIGCF_PRESENT);
        if (list == INVALID_HANDLE_VALUE) { puts("Device query failed."); continue; }
        SP_DEVINFO_DATA dev = {0};
        dev.cbSize = sizeof(dev);
        for (DWORD i=0; SetupDiEnumDeviceInfo(list,i,&dev); i++) {
            char name[512] = {0};
            if (!SetupDiGetDeviceRegistryPropertyA(list,&dev,SPDRP_FRIENDLYNAME,
                    NULL,(BYTE*)name,sizeof(name)-1,NULL))
                strcpy(name,"Unnamed imaging device");
            printf("\n%s\n",name);
            count++;
            DEVPROPTYPE type;
            LONGLONG when = 0;
            if (login <= 0 || !SetupDiGetDevicePropertyW(list,&dev,&arrival,&type,
                (BYTE*)&when,sizeof(when),NULL,0) || type != DEVPROP_TYPE_FILETIME || when <= 0) {
                puts("Timing unavailable."); continue;
            }
            measured++;
            double seconds = (login - when)/10000000.0;
            if (seconds == 0) puts("Arrival coincided with session sign-in.");
            else printf("Last arrival %.2f seconds %s session sign-in.\n",
                        seconds>0 ? seconds : -seconds, seconds>0 ? "before" : "after");
        }
        SetupDiDestroyDeviceInfoList(list);
    }
    if (!count) puts("No present devices found in Camera or Image classes.");
    puts("\nDevice timing alone cannot prove video access or Windows unlock.");
    if (argc == 1) { puts("Press Enter to exit."); getchar(); }
    return measured ? 0 : 1;
}
