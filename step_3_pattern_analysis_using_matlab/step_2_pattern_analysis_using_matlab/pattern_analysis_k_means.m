% Script for doing pattern clustering analysis using k-means clustering on the Walsh Hadamard Transform of the
% per-venue L2 daily profile data written by
% ../step_1_prep_profile_data_for_matlab_pattern_analysis/step_2_clean_and_create_data_for_matlab.py.
% For each venue, the number of clusters is chosen with the elbow method, and clustering is re-run (up to five
% passes) to remove singleton clusters. Cluster assignments, inverse-transformed cluster centers, elbow-test
% results, and per-pass diagnostics are written to L2_<venue>/random_<seed>/<today>/.
% Note that clustering uses all columns of transformed data (including the zero-padded ones).
% A random_number_seed of 1 is the default used for the paper results.
%
% Author: Robin Steuteville
% Contact: Robin.Steuteville@nlr.gov
% Date: November 2026
close all

%% User Inputs
% L2 venues to iterate through and produce results for
L2_venues = {'Fleet', 'Govt', 'Hotel', 'Leisure', 'Med', 'Parking', 'Retail', 'Travel', 'Business'};
% seed used to determine k-means clustering algorithm starting point
% note that for large datasets changing this should not drastically
% change the number of shape of clusters, but for smaller datasets
% changing this could drastically change the resulting number and shape
% of clusters
random_number_seed = 1; % DEFAULT: 1
% number of times to repeat clustering with different initial conditions
% for final clustering runs (not elbow tests)
num_replicates = 20;
% date stamp of the venue_data folder written by
% ../step_1_prep_profile_data_for_matlab_pattern_analysis/step_2_clean_and_create_data_for_matlab.py
input_date = "06_10_2026";
output_date = string(datetime("today", "Format", "MM_dd_yyyy"));

rng(random_number_seed)

% reading all data
disp("Starting L2")
for k = 1:numel(L2_venues)
   disp(L2_venues{k})
   disp("Starting!")
   pattern_analysis(L2_venues{k}, random_number_seed, num_replicates, output_date, input_date);
   disp("Finished!")
end
disp("L2 Finished!")

function [] = pattern_analysis(venue, random_number_seed, num_replicates, output_date, input_date)

   % Path to the venue csvs produced by
   % ../step_1_prep_profile_data_for_matlab_pattern_analysis/step_2_clean_and_create_data_for_matlab.py.
   % Relative to this script's directory (run MATLAB from that directory, as the
   % output dir paths below are also relative).
   venue_data_dir = '../step_1_prep_profile_data_for_matlab_pattern_analysis/venue_data/';
   filename = append(venue_data_dir, input_date, '/L2_', venue, '_cleaned.csv');
   
   AD = readmatrix(filename, 'Delimiter', ',');

   % change this to change the max number of clusters checked by the elbow method to 
   % determin k-means number of clusters
   max_k_clusters = 15; 

   % All outputs (plots + data) go under
   % L2_<venue>/random_<seed>/<output_date>/
   output_base = append('L2_', venue, '/random_', string(random_number_seed), '/', output_date, '/');
   plot_dir_path = output_base;
   data_dir_path = output_base;

   % make plot_dir_path and _data_dir_path if they don't exist
   if isfolder(plot_dir_path) == false
      mkdir(plot_dir_path)
   end

   if isfolder(data_dir_path) == false
      mkdir(data_dir_path)
   end

   % Walsh Hadmard Transform

   w = fwht(AD');
   clear AD  % free input matrix; no longer needed after the transform

   % Traspose of Walsh Coefficient matrix and saving it as Wal because kmeans
   % will be performed on this matrix 
   Wal = w';
   clear w  % free the pre-transpose copy; only Wal is used below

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
   saveas(elbow_test_figure, append(plot_dir_path, 'kmeans_elbow_test_L2_', venue),'jpeg')
   close(elbow_test_figure);

   costcurve_filename = append(data_dir_path, 'kmeans_elbow_test_L2_', venue, '.csv');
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

   %process of finding out indices which have only one member in it

   t = tabulate(idx);

   writematrix(t, append(indices_dir, 'pass1_tabulate.csv'));

   t1 = t(:,1);
   t2 = t(:,2);
   p = find(t2==1); % 'p' gives the cluster numbers which have only one member in it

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

      %process of finding out indices which have only one member in it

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

         % Third Clustering

         [idx,C] = kmeans(Wal,k,'Options',opts,'Replicates',num_replicates);

         writematrix(idx, append(indices_dir, 'pass3_idx.csv'));

         %process of finding out indices which have only one member in it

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

         % Fourth Clustering

         [idx,C] = kmeans(Wal,k,'Options',opts,'Replicates',num_replicates);

         writematrix(idx, append(indices_dir, 'pass4_idx.csv'));

         %process of finding out indices which have only one member in it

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

               % Fifth Clustering

               [idx,C] = kmeans(Wal,k,'Options',opts,'Replicates',num_replicates);

               writematrix(idx, append(indices_dir, 'pass5_idx.csv'));

               %process of finding out indices which have only one member in it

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

   % writing final cluster assignments

   clusters_filename = append(data_dir_path, 'clusters_L2_', venue, '.csv');
   writematrix(idx, clusters_filename);

   % Last step inverse WH transform 

   %use inverse WH transform to get composite pattern for each cluster
   I = ifwht(C');
   inverse_filename = append(data_dir_path, 'inverse_L2_', venue, '.csv');
   writematrix(I, inverse_filename);
end

