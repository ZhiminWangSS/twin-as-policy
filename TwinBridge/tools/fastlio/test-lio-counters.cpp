
#include <cassert>
#include <cstdio>
#define MAXN                (720000)
double s_plot11[MAXN], T1[MAXN];
static double omp_get_wtime(){return 1.0;}
int main(){
for (int mode=0; mode<=1; ++mode){
 int scan_count=0,time_log_counter=0;
 bool runtime_pos_log=mode;
 double preprocess_start_time=0;
 for(long k=0;k<MAXN*3;++k){
 if (scan_count < MAXN) ++scan_count;
 if (runtime_pos_log && scan_count < MAXN)
        s_plot11[scan_count] = omp_get_wtime() - preprocess_start_time;
 if (runtime_pos_log && time_log_counter < MAXN)
            {
 T1[time_log_counter]=1; ++time_log_counter;
 }
 }
 assert(scan_count==MAXN);
 assert(time_log_counter==(mode?MAXN:0));
 assert(s_plot11[MAXN-1]==mode);
 assert(T1[MAXN-1]==mode);
}
puts("Bounded indices OK with logging on and off, 2160000 scans each.");
}
