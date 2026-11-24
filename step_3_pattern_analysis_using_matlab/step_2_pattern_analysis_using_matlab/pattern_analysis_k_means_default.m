% Script for doing pattern clustering analysis using k-means clustering on the Walsh Hadamard Transform of the data.
% Note that this script is for doing clustering with all columns of transformed data (including those that are meaningless).
% K-means with a random_number_see of 500 is the defaut used for the paper results, although comparisons with other random seeds and using
% k-medoids and potentially other clustering methods are also run for comparison to show analysis robustness. 
%
% Author: Robin Steuteville
% Contact: Robin.Steuteville@nlr.gov
% Date: November 2026
close all

%% User Inputs
% L2 and DC venues to iterate through and produce results for
L2_venues = {};
DC_venues = {};
% L2_venues = {'Fleet', 'Govt', 'Hotel', 'Leisure', 'Med', 'Parking', 'Retail', 'Travel', 'Business'};
% DC_venues = {'Fleet', 'Govt', 'Hotel', 'Leisure', 'Med', 'Parking', 'Retail', 'Travel', 'Business'};
% Year range (inclusive) for the DC-only "recent years" analysis. Must match
% DC_analysis_start_year / DC_analysis_end_year in
% step_3_clean_and_create_data_for_matlab.py, since they determine the input
% csv filenames (e.g. DC_cleaned_2022_2023.csv, DC_2022_2023_<label>_cleaned.csv).
DC_analysis_start_year = 2020;
DC_analysis_end_year = 2023;
% if true, also run a pattern analysis on the overall DC sessions from the
% configured year range (uses the DC_cleaned_<year_label>.csv produced by step_1).
run_overall_dc_analysis = true;
% if true, also run pattern analyses on the year-range DC sessions split by
% rated power level (uses the DC_<year_label>_<label>_cleaned.csv files
% produced by step_1's power_level_data output). Labels must match
% DC_POWER_LABELS in step_3_clean_and_create_data_for_matlab.py.
run_dc_power_level_analysis = true;
DC_power_levels = {'20_50', '50_100', '100_250', '250_plus'};
% DC_power_levels = {'20_50'};
% seed used to determine k-means clustering algorithm starting point
% note that for large datasets changing this should not drastically
% change the number of shape of clusters, but for smaller datasets
% changing this could drastically change the resulting number and shape
% of clusters
random_number_seed = 1; % DEFAULT: 500
% number of times to repeat clustering with different initial conditions
% for final clustering runs (not elbow tests)
num_replicates = 20;
input_date = "06_10_2026";
output_date = string(datetime("today", "Format", "MM_dd_yyyy"));

% Year-range label used in DC csv/output filenames (e.g. "2022_2023", or
% just "2022" if start == end). Mirrors the year_label built by step_1's
% step_3_clean_and_create_data_for_matlab.py.
if DC_analysis_start_year == DC_analysis_end_year
   DC_year_label = string(DC_analysis_start_year);
else
   DC_year_label = append(string(DC_analysis_start_year), '_', string(DC_analysis_end_year));
end

rng(random_number_seed)

% reading all data
disp("Starting L2")
for k = 1:numel(L2_venues)
   disp(L2_venues{k})
   disp("Starting!")
   pattern_analysis('L2', L2_venues{k}, random_number_seed, num_replicates, output_date, input_date, false, false, DC_year_label);
   disp("Finished!")
end
disp("L2 Finished!")

disp("Starting DC")
for k = 1:numel(DC_venues)
   pattern_analysis('DC', DC_venues{k}, random_number_seed, num_replicates, output_date, input_date, false, false, DC_year_label);
end
disp("DC finished!")

if run_overall_dc_analysis
   disp(append("Starting overall DC (", DC_year_label, ")"))
   pattern_analysis('DC', append('overall_', DC_year_label), random_number_seed, num_replicates, output_date, input_date, true, false, DC_year_label);
   disp("Overall DC finished!")
end

if run_dc_power_level_analysis
   disp(append("Starting DC by power level (", DC_year_label, ")"))
   for k = 1:numel(DC_power_levels)
      disp(DC_power_levels{k})
      pattern_analysis('DC', DC_power_levels{k}, random_number_seed, num_replicates, output_date, input_date, false, true, DC_year_label);
   end
   disp("DC by power level finished!")
end

function [] = pattern_analysis(l2_or_dc, venue, random_number_seed, num_replicates, output_date, input_date, overall_dc, dc_power_level, dc_year_label)

   % Path to the venue csvs produced by step_1_prep_profile_data_for_matlab_pattern_analysis.
   % Relative to this script's directory (run MATLAB from that directory, as the
   % output dir paths below are also relative).
   venue_data_dir = '../step_1_prep_profile_data_for_matlab_pattern_analysis/venue_data/';
   overall_data_dir = '../step_1_prep_profile_data_for_matlab_pattern_analysis/overall_data/';
   power_level_data_dir = '../step_1_prep_profile_data_for_matlab_pattern_analysis/power_level_data/';
   if overall_dc
      filename = append(overall_data_dir, input_date, '/DC_cleaned_', dc_year_label, '.csv');
   elseif dc_power_level
      filename = append(power_level_data_dir, input_date, '/DC_', dc_year_label, '_', venue, '_cleaned.csv');
   else
      filename = append(venue_data_dir, input_date, '/', l2_or_dc, '_', venue, '_cleaned.csv');
   end
   
   AD = readmatrix(filename, 'Delimiter', ',');

   % change this to change the max number of clusters checked by the elbow method to 
   % determin k-means number of clusters
   max_k_clusters = 15; 

   % dir_path = 'pattern_analysis_results/' + l2_or_dc + '_' + venue + '/random_' + randome_number_seed + '/';

   % All outputs (plots + data) go under
   % k_means/by_venue/<L2|DC>_<venue>/random_<seed>/<output_date>/, or
   % k_means/overall_DC/random_<seed>/<output_date>/ when overall_dc is true.
   if overall_dc
      output_base = append('k_means/overall_DC/random_', string(random_number_seed), '/', output_date, '/');
      paper_plot_dir_path = append('../../../step_4_post_processing_and_graphs/graphs_for_paper_may_2026/elbow_test/k_means/overall_DC/random_', string(random_number_seed), '/', output_date, '/');
   elseif dc_power_level
      output_base = append('k_means/by_dc_power_level/DC_', venue, '/random_', string(random_number_seed), '/', output_date, '/');
      paper_plot_dir_path = append('../../../step_4_post_processing_and_graphs/graphs_for_paper_may_2026/elbow_test/k_means/by_dc_power_level/DC_', venue, '/random_', string(random_number_seed), '/', output_date, '/');
   else
      output_base = append('k_means/by_venue/', l2_or_dc, '_', venue, '/random_', string(random_number_seed), '/', output_date, '/');
      paper_plot_dir_path = append('../../../step_4_post_processing_and_graphs/graphs_for_paper_may_2026/elbow_test/k_means/by_venue/', l2_or_dc, '_', venue, '/random_', string(random_number_seed), '/', output_date, '/');
   end
   plot_dir_path = output_base;
   data_dir_path = output_base;

   % A copy of the elbow-test plot is also written to step_4's paper-graphs
   % folder so it shows up alongside the other figures used in the paper.
   % Path is relative to this script's directory.
   
   % make plot_dir_path and _data_dir_path if they don't exist
   if isfolder(plot_dir_path) == false
      mkdir(plot_dir_path)
   end

   if isfolder(data_dir_path) == false
      mkdir(data_dir_path)
   end

   if isfolder(paper_plot_dir_path) == false
      mkdir(paper_plot_dir_path)
   end

   % AD = AD{:,:};

   % Walsh Hadmard Transform

   w = fwht(AD');
   clear AD  % free input matrix; no longer needed after the transform

   % Traspose of Walsh Coefficient matrix and saving it as Wal because kmeans
   % will be performed on this matrix 
   Wal = w';
   clear w  % free the pre-transpose copy; only Wal is used below

   % writematrix(Wal,'walsh_hadamard_transform_L2_business.csv');

   % Determining number of clusters

   % Process of iteration

   df = 0;
   flag = 0;

   opts = statset('MaxIter',1000);

   D = zeros(1, max_k_clusters);  % preallocate elbow cost curve
   for k = 1:max_k_clusters
   [idx,C,sumd,dist] = kmeans(Wal,k,'Options',opts,'Replicates',num_replicates);
   D(k) = sum(sumd);
   flag = 1;
   end
   for k = 1:length(D)
      if k < max_k_clusters
         df=((D(k)-D(k+1))/D(k))*100;
         flag = 2;
         if abs(df) <= 5
            disp (k);
            flag=3;
         break
         end
      else 
         df = 100;
         flag = 4;
      end
   end

   elbow_test_figure = figure;
   plot(D,'x');
   xlabel('Number of clusters', 'FontSize', 20)
   ylabel('Sum of all distances to centroid within each cluster', 'FontSize', 20)
   set(gca, 'FontSize', 16)  % tick label size
   saveas(elbow_test_figure, append(plot_dir_path, 'kmeans_elbow_test_', l2_or_dc, '_', venue),'jpeg')
   saveas(elbow_test_figure, append(paper_plot_dir_path, 'kmeans_elbow_test_', l2_or_dc, '_', venue),'jpeg')
   close(elbow_test_figure);

   costcurve_filename = append(data_dir_path, 'kmeans_elbow_test_', l2_or_dc, '_', venue, '.csv');
   writematrix(D, costcurve_filename);

   % First Clustering

   [idx,C] = kmeans(Wal,k,'Options',opts,'Replicates',num_replicates);

   % Per-pass diagnostic outputs go in an `indices/` subfolder as CSVs (one
   % file per artifact per pass) instead of one xlsx with many sheets --
   % writematrix is dramatically faster than xlswrite on macOS.
   indices_dir = append(data_dir_path, 'indices/');
   if isfolder(indices_dir) == false
      mkdir(indices_dir)
   end
   writematrix(idx, append(indices_dir, 'pass1_idx.csv'));

   %process of finding out indices which have only one vehicle in it

   t = tabulate(idx);

   writematrix(t, append(indices_dir, 'pass1_tabulate.csv'));

   t1 = t(:,1);
   t2 = t(:,2);
   p = find(t2==1); % 'p' gives the cluster numbers which have only one vehicle in it

   % Deleting particular rows from Wal 

   for i=1:length(p)
      del(i)=find(idx==p(i)); %del gives the numbers of the IDs to be deleted from Wal (i.e. just before kmeans)
   end

   s = length(p);

   if s ~= 0
      writematrix(p, append(indices_dir, 'pass1_singleton_clusters.csv'));
      writematrix(del, append(indices_dir, 'pass1_deleted_rows.csv'));
      Wal(del,:) = [];
      
      %Running kmeans again because there are clustures with one member in it. 

      df = 0;
      flag = 5;
      D2 = zeros(1, k);  % preallocate; k bounds this elbow pass
      for i = 1:k
      [idx,C,sumd,dist] = kmeans(Wal,i,'Options',opts,'Replicates',num_replicates);
      D2(i) = sum(sumd);
      flag = 6;
      end

      for i = 1:length(D2)
         if i < k
            df=((D2(i)-D2(i+1))/D2(i))*100;
            flag = 7;
            if abs(df) <= 5
               disp (i);
               k = i;
               flag=8;
               break
               end
         else 
            df = 100;
            flag = 9;
         end
      end

      % Second Clustering

      [idx,C] = kmeans(Wal,k,'Options',opts,'Replicates',num_replicates);

      writematrix(idx, append(indices_dir, 'pass2_idx.csv'));

      %process of finding out indices which have only one vehicle in it

      flag = 10;
      
      t3 = tabulate(idx);
      t4 = t3(:,1);
      t5 = t3(:,2);
      p2 = find(t5==1);
      writematrix(t3, append(indices_dir, 'pass2_tabulate.csv'));

      % Deleting particular rows from Wal 

      for i=1:length(p2)
         del2(i)=find(idx==p2(i)); %del gives the numbers of the IDs to be deleted from Wal (i.e. just before kmeans)
         flag = 11;
      end

      s1 = length(p2);
      
      if s1 ~= 0
         writematrix(p2, append(indices_dir, 'pass2_singleton_clusters.csv'));
         writematrix(del2, append(indices_dir, 'pass2_deleted_rows.csv'));
         Wal(del2,:) = [];
         flag = 12;

         % process of iteration 

         %Running kmeans again because there are clustures with one member in it. 

         df = 0;
         flag = 13;
         D3 = zeros(1, k);  % preallocate elbow cost curve for this pass
         for i = 1:k
         [idx,C,sumd,dist] = kmeans(Wal,i,'Options',opts,'Replicates',num_replicates);
         D3(i) = sum(sumd);
         flag = 14;
         end


         for i = 1:length(D3)
               if i < k
                  df=((D3(i)-D3(i+1))/D3(i))*100;
                  flag = 15;
                  if abs(df) <= 5
                     disp (i);
                     k = i;
                     flag = 16;
                  break
                  end
               else 
                  df = 100;
                  flag = 17;
               end
         end

         % Second Clustering

         [idx,C] = kmeans(Wal,k,'Options',opts,'Replicates',num_replicates);

         writematrix(idx, append(indices_dir, 'pass3_idx.csv'));

         %process of finding out indices which have only one vehicle in it

         flag = 18;
         t6 = tabulate(idx);

         writematrix(t6, append(indices_dir, 'pass3_tabulate.csv'));

         t7 = t6(:,1);
         t8 = t6(:,2);
         p3 = find(t8==1);

         % Deleting particular rows from Wal 

         for i=1:length(p3)
               del3(i)=find(idx==p3(i)); %del gives the numbers of the IDs to be deleted from Wal (i.e. just before kmeans)
               flag = 19;
         end

         s2 = length(p3);
         if s2 ~= 0
            writematrix(p3, append(indices_dir, 'pass3_singleton_clusters.csv'));
            writematrix(del3, append(indices_dir, 'pass3_deleted_rows.csv'));
         else
            num = 0; 
         end

         Wal(del3,:) = [];
         flag = 20;

         % Process Iteration again 

         %Running kmeans again because there are clustures with one member in it. 

         df = 0;
         flag = 21;
         D4 = zeros(1, k);  % preallocate elbow cost curve for this pass
         for i = 1:k
         [idx,C,sumd,dist] = kmeans(Wal,i,'Options',opts,'Replicates',num_replicates);
         D4(i) = sum(sumd);
         flag = 22;
         end

         for i = 1:length(D4)
               if i < k
                  df=((D4(i)-D4(i+1))/D4(i))*100;
                  flag = 23;
                  if abs(df) <= 5
                     disp (i);
                     k = i;
                     flag = 24;
                  break
                  end
               else 
                  df = 100;
                  flag = 25;
               end
         end

         % Third Clustering

         [idx,C] = kmeans(Wal,k,'Options',opts,'Replicates',num_replicates);

         writematrix(idx, append(indices_dir, 'pass4_idx.csv'));

         %process of finding out indices which have only one vehicle in it

         flag = 26;
         t9 = tabulate(idx);

         writematrix(t9, append(indices_dir, 'pass4_tabulate.csv'));

         t10 = t9(:,1);
         t11 = t9(:,2);
         p4 = find(t11==1);

         % Deleting particular rows from Wal 

         for i=1:length(p4)
               del4(i)=find(idx==p4(i)); %del gives the numbers of the IDs to be deleted from Wal (i.e. just before kmeans)
               flag = 27;
         end

         l = length(p4);
         if l == 0
            disp (k);
            flag = 400;
         else
            Wal(del4,:) = [];
            flag = 28;
            writematrix(p4, append(indices_dir, 'pass4_singleton_clusters.csv'));
            writematrix(del4, append(indices_dir, 'pass4_deleted_rows.csv'));
         end

         % Process Iteration again 

         %Running kmeans again because there are clustures with one member in it. 
         if l ~=0
               df = 0;
               flag = 29;
               D5 = zeros(1, k);  % preallocate elbow cost curve for this pass
               for i = 1:k
               [idx,C,sumd,dist] = kmeans(Wal,i,'Options',opts,'Replicates',num_replicates);
               D5(i) = sum(sumd);
               flag = 30;
               end

               for i = 1:length(D5)
                  if i < k
                     df=((D5(i)-D5(i+1))/D5(i))*100;
                     flag = 31;
                     if abs(df) <= 5
                        disp (i);
                        k = i;
                        flag = 32;
                     break
                     end
                  else 
                     df = 100;
                     flag = 33;
                  end
               end

               % Forth Clustering

               [idx,C] = kmeans(Wal,k,'Options',opts,'Replicates',num_replicates);

               writematrix(idx, append(indices_dir, 'pass5_idx.csv'));

               %process of finding out indices which have only one vehicle in it

               flag = 34;
               t12 = tabulate(idx);

               writematrix(t12, append(indices_dir, 'pass5_tabulate.csv'));

               t13 = t12(:,1);
               t14 = t12(:,2);
               p5 = find(t14==1);

               % Deleting particular rows from Wal 

               for i=1:length(p5)
                  del5(i)=find(idx==p5(i)); %del gives the numbers of the IDs to be deleted from Wal (i.e. just before kmeans)
                  flag = 35;
               end

               l1 = length (p5);

               if l1 == 0
                  disp (k);
                  flag = 500;
               else
                  Wal(del5,:) = [];
                  flag = 37;
                  writematrix(p5, append(indices_dir, 'pass5_singleton_clusters.csv'));
                  writematrix(del5, append(indices_dir, 'pass5_deleted_rows.csv'));
               end
         end
      else
         num = 0; 
      end
   else
      num = 0; 
   end

   % No need to run kmeans again as it is already done! 

   % writing csvs just to keep a check no need in final program

   clusters_filename = append(data_dir_path, 'clusters_', l2_or_dc, '_', venue, '.csv');
   writematrix(idx, clusters_filename);

   % Last step inverse WH transform 

   %use inverse WH transform to get composite pattern for cluste
   I = ifwht(C');
   inverse_filename = append(data_dir_path, 'inverse_', l2_or_dc, '_', venue, '.csv');
   writematrix(I, inverse_filename);
end

